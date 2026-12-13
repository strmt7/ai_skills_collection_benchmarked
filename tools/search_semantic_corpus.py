#!/usr/bin/env python3
"""Query a fresh local CocoIndex corpus and verify every returned source span."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import prepare_semantic_corpus as corpus
import yaml
from _bootstrap_paths import checked_path
from prepare_crawl4ai_source import digest_file, runtime_sources

ROOT = Path(__file__).resolve().parents[1]
SEARCH_LIMITS = range(1, 21)
CLIENT = """import importlib.metadata,json,sys,msgspec
from cocoindex_code.client import search,project_status,daemon_status
request=json.load(sys.stdin)
response=search(**request)
print(json.dumps({'response':msgspec.to_builtins(response),
                  'project_status':msgspec.to_builtins(project_status(request['project_root'])),
                  'daemon_status':msgspec.to_builtins(daemon_status()),
                  'versions':{name:importlib.metadata.version(name) for name in ('cocoindex','cocoindex-code')},
                  'python_version':sys.version.split()[0]}))
"""


def _verify_source_span(hit: dict[str, Any], raw: bytes) -> None:
    text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.removesuffix("\n").split("\n") if text else []
    start, end = hit["start_line"], hit["end_line"]
    if any(type(value) is not int for value in (start, end)) or not 1 <= start <= end <= len(lines):
        raise ValueError("invalid one-based source coordinates")
    content = hit["content"].replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")
    if not content or content not in "\n".join(lines[start - 1 : end]):
        raise ValueError("retrieved content differs from its source span")


def _verify_hit(
    hit: Any,
    manifest: dict[str, Any],
    paths: list[str],
    matcher: sqlite3.Connection,
    source: Callable[[str], bytes],
) -> dict[str, Any]:
    if (
        not isinstance(hit, dict)
        or not isinstance(hit.get("file_path"), str)
        or not isinstance(hit.get("content"), str)
    ):
        raise ValueError("malformed search hit")
    name = hit["file_path"]
    if name not in manifest["files"] or manifest["files"][name]["excluded_reason"] is not None:
        raise ValueError("result is outside the selected text corpus")
    if paths and not any(matcher.execute("SELECT ? GLOB ?", (name, pattern)).fetchone()[0] for pattern in paths):
        raise ValueError("result is outside the requested path scope")
    _verify_source_span(hit, source(name))
    if type(hit["score"]) not in (float, int) or not math.isfinite(hit["score"]):
        raise ValueError("nonfinite or invalid similarity score")
    return {"path": name, "sha256": manifest["files"][name]["sha256"], "source_span_verified": True}


def verify_response(
    response: dict[str, Any], base: Path, manifest: dict[str, Any], paths: list[str], limit: int
) -> list[dict[str, Any]]:
    """Validate each provider hit against the exact indexed source.

    Parameters
    ----------
    response : dict
        One successful provider result page with hit data and an offset of zero.
    base : Path
        Prepared corpus directory containing the indexed ``tree``.
    manifest : dict
        Admitted corpus manifest with selected paths and their byte digests.
    paths : list[str]
        SQLite GLOB path filters. An empty list allows the full selected corpus.
    limit : int
        Maximum number of hits allowed in this response.

    Returns
    -------
    list[dict]
        Verified path, SHA-256 and span confirmation for each hit, in provider order.

    Raises
    ------
    ValueError
        If counts, scope, source bytes, coordinates or similarity scores disagree.
    OSError
        If a required corpus file cannot be read.
    """
    hits = response.get("results")
    if response.get("success") is not True or not isinstance(hits, list) or not hits or len(hits) > limit:
        raise ValueError("search failed, returned no hits, or exceeded the limit")
    if (
        type(response.get("total_returned")) is not int
        or type(response.get("offset")) is not int
        or response["total_returned"] != len(hits)
        or response["offset"] != 0
    ):
        raise ValueError("inconsistent search counts or offset")
    path_counts = Counter(
        hit["file_path"] for hit in hits if isinstance(hit, dict) and isinstance(hit.get("file_path"), str)
    )
    cached_sources: dict[str, bytes] = {}
    remaining_cache_bytes = corpus.MAX_FILE_BYTES

    def source(name: str) -> bytes:
        nonlocal remaining_cache_bytes
        cached = cached_sources.get(name)
        if cached is not None:
            return cached
        raw = corpus.regular_file(base / "tree", name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest["files"][name]["sha256"]:
            raise ValueError("retrieved file differs from its source binding")
        if path_counts[name] > 1 and len(raw) <= remaining_cache_bytes:
            cached_sources[name] = raw
            remaining_cache_bytes -= len(raw)
        return raw

    with closing(sqlite3.connect(":memory:")) as matcher:
        return [_verify_hit(hit, manifest, paths, matcher, source) for hit in hits]


def local_environment(root: Path, base: Path, python: Path, providers: Path, proof: Path) -> dict[str, str]:
    """Bind an explicitly selected CPU provider and its pinned local model.

    Parameters
    ----------
    root : Path
        Qualified provider checkout containing the runtime and model proof.
    base : Path
        Prepared corpus containing the provider model and runtime settings.
    python : Path
        Exact interpreter executable inside the provider checkout.
    providers : Path
        Directory of the admitted provider distributions.
    proof : Path
        Local model inventory and digest record.

    Returns
    -------
    dict[str, str]
        Environment for the offline search child, with the exact runtime and CPU settings.
    """
    for path in (python, providers):
        corpus.checked_output(root, path)
    corpus.regular_file(root, python.relative_to(root).as_posix())
    settings = yaml.safe_load(corpus.regular_file(base, "config/global_settings.yml").read_text(encoding="utf-8"))
    embedding = settings["embedding"]
    model = Path(embedding["model"]).resolve(strict=True)
    corpus.checked_output(root, model)
    if embedding.get("provider") != "sentence-transformers" or embedding.get("device") != "cpu":
        raise ValueError("only the explicitly configured local CPU model is qualified")
    if not providers.is_dir():
        raise ValueError("provider directory is missing")
    proof_raw = corpus.regular_file(root, proof.relative_to(root).as_posix()).read_bytes()
    model_proof = json.loads(proof_raw)
    if model_proof.get("custom_code_present") is not False:
        raise ValueError("model proof must exclude custom code")
    expected = model_proof["files"]
    if isinstance(expected, list):
        expected = runtime_sources({"runtime_files": expected})
    if {p.relative_to(model).as_posix() for p in model.rglob("*") if p.is_file()} != set(expected):
        raise ValueError("local model inventory differs from the pinned proof")
    for name, digest in expected.items():
        if digest_file(corpus.regular_file(model, name)) != digest:
            raise ValueError("local model differs from the pinned proof")
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith(("COCOINDEX_", "PYTHON"))}
    env.update(
        PYTHONPATH=str(providers),
        PYTHONSAFEPATH="1",
        PYTHONNOUSERSITE="1",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHON_DOTENV_DISABLED="1",
        COCOINDEX_CODE_DIR=str(base / "config"),
        COCOINDEX_CODE_RUNTIME_DIR=str(base / "runtime"),
        COCOINDEX_DISABLE_USAGE_TRACKING="1",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        OMP_NUM_THREADS="4",
        MKL_NUM_THREADS="4",
        TOKENIZERS_PARALLELISM="false",
    )
    return env


def relative_linux_runtime(base: Path, name: str) -> str:
    """Resolve a short socket directory for an owned Linux daemon.

    Parameters
    ----------
    base : Path
        Corpus directory containing the existing daemon runtime directory.
    name : str
        Runtime directory name with a twelve-digit lowercase hexadecimal suffix.

    Returns
    -------
    str
        Path relative to the indexed corpus tree.

    Raises
    ------
    ValueError
        If the platform or the runtime directory identity is unsupported.
    """
    if (
        sys.platform != "linux"
        or not re.fullmatch(r"runtime-[a-f0-9]{12}", name)
        or not checked_path(base, name).is_dir()
    ):
        raise ValueError("Select an existing private Linux runtime directory inside the corpus")
    # Both the daemon and search client start in base/tree. The relative socket
    # address stays short even after the checkout or corpus is relocated.
    return "../" + name


def build_parser() -> argparse.ArgumentParser:
    """Declare the exact local runtime, corpus and query arguments.

    Returns
    -------
    argparse.ArgumentParser
        Parser for a source-verified local CPU search.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--provider-root", type=Path, help="Qualified tool checkout; defaults to the source root")
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--provider-dir", type=Path, required=True)
    parser.add_argument("--model-proof", type=Path, required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--path", action="append", default=[])
    parser.add_argument("--limit", type=int, choices=SEARCH_LIMITS, default=3)
    parser.add_argument("--supervised-daemon", action="store_true", help="Use an already running private daemon")
    parser.add_argument("--linux-runtime-dir", help="Private runtime directory name for a supervised Linux daemon")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None, *, managed_linux_socket: bool = False) -> int:
    """Run a qualified local search and print its source verification result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process arguments.
    managed_linux_socket : bool
        Use the private socket directory allocated by the Linux phase reaper.

    Returns
    -------
    int
        Zero for verified hits or one for a reported retrieval or binding failure.

    Notes
    -----
    Standard output contains a short disposition or the full report with ``--json``.
    The corpus is checked before and after retrieving results.
    """
    args = build_parser().parse_args(argv)
    try:
        if args.linux_runtime_dir is not None and not args.supervised_daemon:
            raise ValueError("A private Linux runtime directory requires supervised daemon mode")
        if managed_linux_socket and (not args.supervised_daemon or args.linux_runtime_dir is not None):
            raise ValueError("Select the owned Linux socket directory in supervised daemon mode")
        root = args.root.resolve(strict=True)
        provider_root = (args.provider_root or root).resolve(strict=True)
        base = corpus.checked_output(root, args.corpus)
        manifest_raw = corpus.regular_file(base, "manifest.json").read_bytes()
        manifest = json.loads(manifest_raw)
        before = corpus.prepare(root, base, manifest["prefixes"], check=True)
        if not before["ok"]:
            raise ValueError("stale corpus: " + "; ".join(before["errors"]))
        python = args.python.resolve(strict=True)
        env = local_environment(
            provider_root,
            base,
            python,
            args.provider_dir.resolve(strict=True),
            args.model_proof.resolve(strict=True),
        )
        if args.supervised_daemon:
            env["COCOINDEX_CODE_DAEMON_SUPERVISED"] = "1"
        if managed_linux_socket or args.linux_runtime_dir is not None:
            if managed_linux_socket:
                from _linux_provider_process import socket_runtime_directory

                runtime_directory = str(socket_runtime_directory())
            else:
                runtime_directory = relative_linux_runtime(base, args.linux_runtime_dir)
            env["COCOINDEX_CODE_RUNTIME_DIR"] = runtime_directory
            env.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
        request = {
            "project_root": str(base / "tree"),
            "query": args.query,
            "paths": args.path or None,
            "limit": args.limit,
            "offset": 0,
        }
        result = subprocess.run(
            [str(python), "-P", "-B", "-c", CLIENT],
            input=json.dumps(request),
            env=env,
            cwd=base / "tree",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=180,
            check=True,
        )
        report = json.loads(result.stdout)
        checks = verify_response(report["response"], base, manifest, args.path, args.limit)
        after = corpus.prepare(root, base, manifest["prefixes"], check=True)
        if not after["ok"] or corpus.regular_file(base, "manifest.json").read_bytes() != manifest_raw:
            raise ValueError("source binding changed during retrieval")
        if (
            report["project_status"].get("indexing") is not False
            or report["project_status"].get("index_exists") is not True
        ):
            raise ValueError("index is missing or still changing")
        report.update(
            ok=True,
            source_root=str(root),
            provider_root=str(provider_root),
            source_checks=checks,
            manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),
            query=request,
            stderr=result.stderr,
            retrieval_quality_established=False,
            agent_efficacy_scored=False,
        )
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError, subprocess.SubprocessError) as exc:
        report = {"ok": False, "errors": [str(exc)]}
    print(
        json.dumps(report, indent=2)
        if args.json
        else ("OK: source-verified semantic hits" if report["ok"] else "ERROR: " + "; ".join(report["errors"]))
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
