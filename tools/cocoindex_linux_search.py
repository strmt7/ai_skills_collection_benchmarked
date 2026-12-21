"""Index or search a source-bound corpus with an owned Linux CPU daemon."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from typing import Any

import _agent_tool_runtime as owned
import _linux_provider_process as process
import cocoindex_runtime
import prepare_semantic_corpus as corpus
import setup_cocoindex_linux as provider
from _bootstrap_paths import checked_path
from _provider_launch import write_json

DAEMON = """
import resource
from cocoindex_code.daemon import run_daemon
limit = 256 * 1024**2
resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
run_daemon()
"""
INDEX = "from cocoindex_code.cli import app; app()"


@contextmanager
def foreground_daemon(tree: Path, runtime: Path, env: dict[str, str]) -> Iterator[subprocess.Popen[bytes]]:
    """Start, supervise and reap the private CPU search daemon.

    Parameters
    ----------
    tree : Path
        Prepared corpus tree used as the daemon’s working directory.
    runtime : Path
        Owned runtime directory for its Unix socket and process record.
    env : dict[str, str]
        Admitted provider environment passed to the child process.

    Yields
    ------
    subprocess.Popen[bytes]
        Owned daemon process after its private listener opens.

    Raises
    ------
    ValueError
        If the private listener cannot become ready.
    RuntimeError
        If shutdown fails after an otherwise successful operation.

    Notes
    -----
    The worker waits for the daemon to exit and checks that the socket and PID file
    were removed. An operation error keeps priority over any shutdown error.
    """
    listener = runtime / "daemon.sock"
    pid_file = runtime / "daemon.pid"
    daemon = subprocess.Popen([sys.executable, "-P", "-B", "-c", DAEMON], cwd=tree, env=env, stdin=subprocess.DEVNULL)
    primary: BaseException | None = None
    try:
        deadline = time.monotonic() + 40
        while not listener.is_socket():
            if daemon.poll() is not None or time.monotonic() >= deadline:
                raise ValueError("The private CocoIndex daemon did not open its listener")
            time.sleep(0.1)
        yield daemon
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            if daemon.poll() is None:
                daemon.terminate()
            try:
                daemon.wait(timeout=12)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait(timeout=5)
            if listener.exists() or pid_file.exists() or daemon.returncode != 0:
                raise RuntimeError(
                    f"The private CocoIndex daemon failed to shut down cleanly (exit {daemon.returncode})"
                )
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            if primary is None:
                raise
            primary.add_note(str(error))


def worker(arguments: list[str]) -> int:
    """Run one owned index or search operation inside the admitted runtime.

    Parameters
    ----------
    arguments : list[str]
        Launcher-supplied action, project path, corpus path, provider profile,
        operation identity and optional query arguments.

    Returns
    -------
    int
        Zero for success or one for a recorded native operation failure.

    Notes
    -----
    The worker writes the native operation result under its diagnostics directory.
    """
    import search_semantic_corpus as adapter

    action, source_root, selected, profile, operation, *query = arguments
    root = Path(source_root)
    base = corpus.checked_output(root, Path(selected))
    home = owned.home_path(provider.ROOT, Path(profile))
    if Path(sys.prefix).resolve() != checked_path(home, "runtime"):
        raise ValueError("Select the admitted Linux CocoIndex runtime")
    diagnostics = checked_path(base, "operations/" + operation)
    runtime = process.socket_runtime_directory()
    tree = checked_path(base, "tree")
    python = Path(sys.executable)
    packages = checked_path(home, f"runtime/lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages")
    proof = provider.ROOT / provider.INPUTS / "model.json"
    env = adapter.local_environment(provider.ROOT, base, python, packages, proof)
    env.update(
        COCOINDEX_CODE_DAEMON_SUPERVISED="1",
        COCOINDEX_CODE_RUNTIME_DIR=str(runtime),
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        MALLOC_ARENA_MAX="2",
    )
    result: dict[str, Any]
    try:
        with foreground_daemon(tree, runtime, env) as daemon:
            if action == "index":
                subprocess.run([python, "-P", "-B", "-c", INDEX, "index"], cwd=tree, env=env, check=True, timeout=360)
                os.environ.update(env)
                result = {"ok": True, "native_index_status": cocoindex_runtime.wait_for_index(tree, timeout=45)}
            else:
                native = diagnostics / "search.native.json"
                with native.open("x", encoding="utf-8", newline="\n") as stream, redirect_stdout(stream):
                    adapter.main(
                        [
                            "--json",
                            "--supervised-daemon",
                            "--root",
                            source_root,
                            "--provider-root",
                            str(provider.ROOT),
                            "--corpus",
                            selected,
                            "--python",
                            str(python),
                            "--provider-dir",
                            str(packages),
                            "--model-proof",
                            str(proof),
                            *query,
                        ],
                        managed_linux_socket=True,
                    )
                result = json.loads(native.read_bytes())
        result["daemon_exit_code"] = daemon.returncode
        result["socket_runtime"] = str(runtime)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        result = {"ok": False, "errors": [str(error), *getattr(error, "__notes__", [])]}
    write_json(diagnostics / "result.json", result)
    return int(not result["ok"])


def verify_socket_cleanup(report: dict[str, Any]) -> None:
    """Require the worker's private socket directory to be gone after reaping."""
    value = report.get("socket_runtime")
    if type(report.get("daemon_exit_code")) is not int or report["daemon_exit_code"] != 0:
        raise ValueError("Missing or unsuccessful CocoIndex daemon exit")
    if not isinstance(value, str):
        raise ValueError("Missing CocoIndex socket directory evidence")
    runtime = Path(value)
    if not runtime.is_absolute() or not runtime.name.startswith(process.SOCKET_RUNTIME_PREFIX):
        raise ValueError("Unexpected CocoIndex socket directory")
    if runtime.parent.resolve(strict=True) / runtime.name != runtime:
        raise ValueError("Unexpected CocoIndex socket directory parent")
    try:
        runtime.lstat()
    except FileNotFoundError:
        return
    raise ValueError("The private CocoIndex socket directory survived shutdown")


def prepared_corpus(root: Path, base: Path, home: Path, args: argparse.Namespace) -> tuple[dict[str, Any], list[str]]:
    """Prepare a new corpus or verify the existing corpus and its settings.

    Parameters
    ----------
    root : Path
        Git checkout providing the source files.
    base : Path
        Corpus directory inside the source checkout’s local workspace.
    home : Path
        Admitted provider profile that supplies the model and runtime configuration.
    args : argparse.Namespace
        Parsed index or search request. An index supplies its explicit source prefixes.

    Returns
    -------
    tuple[dict[str, Any], list[str]]
        Corpus preparation result and the exact selected prefixes.

    Raises
    ------
    ValueError
        If a search has no prepared corpus or the corpus binding is stale.
    """
    existing = base.exists()
    if args.command == "index":
        prefixes = args.prefix
    else:
        if not existing:
            raise ValueError("Run the Linux index command for this corpus first")
        prefixes = json.loads(corpus.regular_file(base, "manifest.json").read_bytes())["prefixes"]
    prepared = corpus.prepare(root, base, prefixes, check=existing)
    if not prepared["ok"]:
        raise ValueError("Stale corpus. Select a new corpus path. " + "\n".join(prepared["errors"]))
    cocoindex_runtime.configure(home, base, check=existing)
    return prepared, prefixes


def operate(
    root: Path, base: Path, home: Path, args: argparse.Namespace, env: dict[str, str], guard: int
) -> dict[str, Any]:
    """Execute a source-bound native index or search under the controller lock.

    Parameters
    ----------
    root : Path
        Git checkout supplying current source bytes.
    base : Path
        Prepared corpus location, or the location to create for a fresh index.
    home : Path
        Admitted provider profile containing the Linux CPU runtime.
    args : argparse.Namespace
        Validated command options, including any query and path scope.
    env : dict[str, str]
        Verified provider environment for the supervised process.
    guard : int
        Open descriptor for the controller lock held across the operation.

    Returns
    -------
    dict[str, Any]
        Native report, source binding, manifest digest and diagnostics location.

    Raises
    ------
    ValueError
        If the owned worker fails or the source binding changes during the operation.
    """
    prepared, prefixes = prepared_corpus(root, base, home, args)
    manifest = corpus.regular_file(base, "manifest.json").read_bytes()
    operation = uuid.uuid4().hex[:12]
    diagnostics = checked_path(base, "operations/" + operation)
    diagnostics.mkdir(mode=0o700, parents=True)
    query = []
    if args.command == "search":
        query = [f"--query={args.query}", f"--limit={args.limit}", *(f"--path={pattern}" for pattern in args.path)]
    command = owned.script_command(
        provider.ROOT,
        checked_path(home, "runtime/bin/python"),
        "cocoindex_linux_search.py",
        "_worker",
        args.command,
        root,
        base,
        home,
        operation,
        *query,
    )
    with checked_path(diagnostics, "output.log").open("xb") as stream:
        status = process.run(
            [str(value) for value in command],
            base / "tree",
            env,
            stream,
            guard_fd=guard,
            timeout=520,
            memory_limit=10 * 1024**3,
            unix_socket=True,
        )
    write_json(diagnostics / "process.json", status)
    report_path = checked_path(diagnostics, "result.json")
    report = json.loads(report_path.read_bytes()) if report_path.is_file() else {}
    if status["exit_code"] != 0 or report.get("ok") is not True:
        detail = "\n".join(report.get("errors", [])) or status["termination_reason"] or f"exit {status['exit_code']}"
        raise ValueError(f"Native CocoIndex {args.command} failed ({detail}). Diagnostics are in {diagnostics}")
    verify_socket_cleanup(report)
    after = corpus.prepare(root, base, prefixes, check=True)
    if not after["ok"] or corpus.regular_file(base, "manifest.json").read_bytes() != manifest:
        raise ValueError("Source binding changed during the native operation")
    return {
        **prepared,
        **report,
        "source_root": str(root),
        "provider_root": str(provider.ROOT),
        "corpus": str(base),
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "diagnostics": str(diagnostics),
    }


def execute(args: argparse.Namespace) -> dict[str, Any]:
    """Admit and run the selected Linux index or search command.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed command, source checkout, corpus, provider and optional receipt path.

    Returns
    -------
    dict[str, Any]
        Complete verified operation report.

    Notes
    -----
    The operation holds the corpus lock while running and while writing an optional
    full receipt to a new path outside the corpus and provider cache.
    """
    provider.require_linux()
    uv = args.uv or shutil.which("uv")
    if not uv:
        raise ValueError("Select the trusted uv executable with --uv")
    setup = provider.Setup(Path(uv), offline=True)
    home = Path(setup.prepare(install=False)["home"])
    root = args.root.resolve(strict=True)
    base = cocoindex_runtime.corpus_path(home, args.corpus, root)
    if base.is_relative_to(setup.base):
        raise ValueError("Select a corpus outside the provider cache")
    lock_name = hashlib.sha256(os.fsencode(base)).hexdigest()
    lock = checked_path(root, f".venv/cocoindex-search-locks/{lock_name}.lock")
    if lock.is_relative_to(base) or base.is_relative_to(lock.parent):
        raise ValueError("Select a corpus outside the shared search locks")
    output = None if args.output is None else corpus.checked_output(root, root / args.output)
    if output is not None and (
        output.exists() or any(output.is_relative_to(path) for path in (base, setup.base, lock.parent))
    ):
        raise ValueError("Select a new receipt path outside the corpus, provider cache and search locks")
    lock.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with provider.setup_lock(lock) as guard:
        report = operate(root, base, home, args, setup.environment(), guard)
        if output is not None:
            output.parent.mkdir(exist_ok=True, parents=True)
            with output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(report, indent=2) + "\n")
    return report


def search_summary(report: dict[str, Any]) -> dict[str, Any]:
    """Project a successful search report to source locations and its receipt.

    Parameters
    ----------
    report : dict[str, Any]
        Complete verified report with manifest digest, diagnostics and ordered hits.

    Returns
    -------
    dict[str, Any]
        Source root, manifest identity, native receipt path and one-based hit spans.
    """
    return {
        "ok": True,
        "source_root": report["source_root"],
        "manifest_sha256": report["manifest_sha256"],
        "native_receipt": str(Path(report["diagnostics"]) / "search.native.json"),
        "hits": [
            {"path": hit["file_path"], "start_line": hit["start_line"], "end_line": hit["end_line"]}
            for hit in report["response"]["results"]
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``cocoindex_linux_search.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=provider.ROOT, help="Git project to index")
    parser.add_argument("--uv", type=Path, help="Trusted uv executable. Defaults to uv on PATH.")
    commands = parser.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index")
    index.add_argument("--prefix", action="append", required=True)
    search = commands.add_parser("search")
    search.add_argument("--query", required=True)
    search.add_argument("--path", action="append", default=[])
    search.add_argument("--limit", type=int, choices=range(1, 21), default=5)
    search.add_argument("--summary", action="store_true", help="Print source locations and the complete receipt path.")
    for command in (index, search):
        command.add_argument("--corpus", type=Path, required=True)
        command.add_argument("--output", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run local CPU indexing or source-verified search and print the result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process arguments.

    Returns
    -------
    int
        Zero for success or one for a reported operation failure.

    Notes
    -----
    The public command prints a JSON report. A successful search with ``--summary``
    prints source locations and the full receipt path. The controller’s worker
    entry point writes its separate diagnostics report.
    """
    arguments = sys.argv[1:] if argv is None else argv
    if arguments[:1] == ["_worker"]:
        return worker(arguments[1:])
    parser = build_parser()
    args = parser.parse_args(arguments)
    try:
        result = execute(args)
        if args.command == "search" and args.summary and result["ok"]:
            result = search_summary(result)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result = {"ok": False, "errors": [str(error)]}
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
