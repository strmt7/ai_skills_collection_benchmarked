"""Install or check the checkout-owned Linux CPU CocoIndex provider."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

import _agent_tool_runtime as owned
import _linux_provider_process as process
import cocoindex_runtime
import prepare_cocoindex_source as source
import verify_cocoindex_linux as linux
from _bootstrap_paths import checked_path
from _provider_launch import admit_owner, write_json
from prepare_semantic_corpus import fingerprint

ROOT = source.ROOT
INPUTS = source.INPUTS
UV_PIN = "toolchains/bootstrap/manifest.json"
PROVIDER = "cocoindex-linux"
NETWORK_SETTINGS = {
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
    "ssl_cert_file",
    "ssl_cert_dir",
    "requests_ca_bundle",
}
IDENTITY_FILES = [
    UV_PIN,
    *[
        f"{INPUTS}/{name}"
        for name in (
            "linux.json",
            "source.json",
            "model.json",
            "LICENSE",
            "CATALOG_BUILD_NOTICE.txt",
            "requirements.txt",
            "requirements-build.txt",
            "requirements-bootstrap.txt",
        )
    ],
    *[
        f"tools/{name}.py"
        for name in (
            "setup_cocoindex_linux",
            "_linux_provider_process",
            "_agent_tool_runtime",
            "_provider_launch",
            "_bootstrap_paths",
            "cocoindex_runtime",
            "prepare_cocoindex_source",
            "prepare_crawl4ai_source",
            "prepare_semantic_corpus",
            "verify_cocoindex_linux",
            "verify_cocoindex_wheel",
        )
    ],
]


def require_linux() -> None:
    if sys.platform == "linux" and platform.machine() == "x86_64":
        libc, _, version = (os.confstr("CS_GNU_LIBC_VERSION") or "").partition(" ")
        if libc == "glibc" and tuple(map(int, version.split("."))) >= (2, 28):
            return
    raise ValueError("CocoIndex setup requires Linux x86_64 with glibc 2.28 or later")


@contextmanager
def setup_lock(path: Path) -> Iterator[int]:
    if sys.platform == "linux":
        import fcntl

        with path.open("a+b") as stream:
            deadline = time.monotonic() + 600
            while True:
                try:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Another CocoIndex setup still owns the cache lock") from None
                    time.sleep(0.1)
            yield stream.fileno()
        return
    raise ValueError("The provider setup lock requires Linux")


def artifact(pin: dict[str, Any], kind: str) -> tuple[str, str, int, str]:
    if kind == "source":
        url, size, digest = (pin["archive_" + name] for name in ("url", "bytes", "sha256"))
    else:
        url, size, digest = (pin["core"][name] for name in ("url", "bytes", "sha256"))
    parts = urlsplit(url)
    name = parts.path.rsplit("/", 1)[-1]
    if (
        parts.scheme != "https"
        or parts.netloc != "files.pythonhosted.org"
        or not parts.path.startswith("/packages/")
        or parts.query
        or parts.fragment
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]+", name)
        or not re.fullmatch(r"[a-f0-9]{64}", digest)
        or type(size) is not int
        or size < 1
    ):
        raise ValueError("Expected an exact pinned PyPI artifact")
    return url, name, size, digest


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download(pin: dict[str, Any], kind: str, target: Path) -> None:
    url, name, size, digest = artifact(pin, kind)
    if target.name != name:
        raise ValueError("The artifact destination must retain its pinned filename")
    opener = build_opener(NoRedirect())
    with opener.open(url, timeout=60) as response, target.open("xb") as output:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("Pinned PyPI artifact response differs from the requested URL")
        remaining = size + 1
        while remaining:
            block = response.read(min(remaining, 65536))
            if not block:
                break
            output.write(block)
            remaining -= len(block)
    check_artifact(target, size, digest)
    print(json.dumps({"url": url, "status": 200, "bytes": size, "sha256": digest}))


def check_artifact(path: Path, size: int, digest: str) -> None:
    if not path.is_file() or path.stat().st_size != size or fingerprint(path) != (digest, size):
        raise ValueError(f"Pinned artifact is missing or differs from its manifest: {path}")


def active_profile(base: Path, identity: str, receipt: object) -> Path:
    if (
        not isinstance(receipt, dict)
        or type(receipt.get("schema_version")) is not int
        or receipt["schema_version"] != 1
    ):
        raise ValueError("Invalid active CocoIndex profile schema")
    name = receipt.get("profile")
    if (
        receipt.get("identity") != identity
        or not isinstance(name, str)
        or not re.fullmatch(r"profile-[0-9a-f]{12}", name)
    ):
        raise ValueError("Active CocoIndex profile differs from this setup or its pinned inputs")
    return checked_path(base, name)


class Setup:
    def __init__(self, uv: Path, *, offline: bool) -> None:
        self.offline = offline
        self.lock_fd: int | None = None
        self.uv = uv.resolve(strict=True)
        if not self.uv.is_file() or not os.access(self.uv, os.X_OK):
            raise ValueError("Select an executable uv installation")
        self.uv_version = json.loads((ROOT / UV_PIN).read_bytes())["uv"]["version"]
        self.source = json.loads((ROOT / INPUTS / "source.json").read_bytes())
        self.linux = json.loads((ROOT / INPUTS / "linux.json").read_bytes())
        self.identity = owned.input_identity(ROOT, IDENTITY_FILES)
        root_id = hashlib.sha256(os.fsencode(ROOT)).hexdigest()[:16]
        self.base = owned.home_path(ROOT, ROOT / ".venv/agent-tools" / f"{PROVIDER}-{root_id}")

    def environment(self) -> dict[str, str]:
        env = {key: value for key, value in os.environ.items() if key.lower() in NETWORK_SETTINGS}
        for key, relative in {
            "UV_CACHE_DIR": "uv-cache",
            "TMPDIR": "tmp",
            "XDG_CACHE_HOME": "xdg/cache",
            "XDG_CONFIG_HOME": "xdg/config",
            "XDG_DATA_HOME": "xdg/data",
            "XDG_STATE_HOME": "xdg/state",
            "HF_HOME": "huggingface",
            "TORCH_HOME": "torch",
        }.items():
            path = checked_path(self.base, relative)
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
            env[key] = str(path)
        env.update(
            PATH=os.defpath,
            LC_ALL="C.UTF-8",
            UV_CONCURRENT_DOWNLOADS="4",
            UV_CONCURRENT_INSTALLS="2",
            UV_CONCURRENT_BUILDS="1",
            UV_HTTP_TIMEOUT="60",
            HF_HUB_OFFLINE="1",
            HF_HUB_DISABLE_XET="1",
            HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
            HF_HUB_DISABLE_TELEMETRY="1",
            HF_HUB_DOWNLOAD_TIMEOUT="60",
            TRANSFORMERS_OFFLINE="1",
            COCOINDEX_DISABLE_USAGE_TRACKING="1",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            RAYON_NUM_THREADS="2",
            TOKENIZERS_PARALLELISM="false",
            SOURCE_DATE_EPOCH=str(self.source["source_date_epoch"]),
        )
        return env

    def phase(
        self, home: Path, name: str, command: list[str | Path], *, online_model: bool = False, timeout: int = 600
    ) -> Path:
        logdir = checked_path(home, "logs/" + name + "-" + uuid.uuid4().hex[:12])
        logdir.mkdir(mode=0o700, parents=True)
        env = self.environment()
        if online_model:
            env["HF_HUB_OFFLINE"] = "0"
        output = logdir / "output.log"
        with output.open("xb") as stream:
            result = process.run(
                [str(value) for value in command], home, env, stream, timeout=timeout, guard_fd=self.lock_fd
            )
        write_json(logdir / "process.json", result)
        if result["exit_code"] != 0:
            failure = result["termination_reason"] or f"exit {result['exit_code']}"
            raise ValueError(f"{name} failed ({failure}); native diagnostics: {logdir}")
        return output

    def command(self, *args: str | Path, offline: bool = False) -> list[str | Path]:
        command: list[str | Path] = [self.uv, "--no-config", "--no-progress", "--color", "never", "--system-certs"]
        if self.offline or offline:
            command.append("--offline")
        return [*command, *args]

    def cached(self, kind: str, home: Path | None = None) -> Path:
        pin = self.source if kind == "source" else self.linux
        _, name, size, digest = artifact(pin, kind)
        target = checked_path(self.base, f"inputs/{digest}/{name}")
        if not target.exists() and home is not None and not self.offline:
            staged = checked_path(home, "downloads/" + name)
            staged.parent.mkdir(exist_ok=True)
            self.phase(home, "fetch-" + kind, self.worker(Path(sys.executable), "download", kind, staged))
            check_artifact(staged, size, digest)
            target.parent.mkdir(parents=True, exist_ok=True)
            staged.replace(target)
        check_artifact(target, size, digest)
        return target

    @staticmethod
    def worker(python: Path, *args: str | Path) -> list[str | Path]:
        return owned.script_command(ROOT, python, "setup_cocoindex_linux.py", "_worker", *args)

    def model(self, home: Path, runtime: Path, core: Path) -> None:
        key = hashlib.sha256((ROOT / INPUTS / "model.json").read_bytes()).hexdigest()
        cached = checked_path(self.base, "models/" + key)
        model = checked_path(home, "model")
        if cached.exists():
            cocoindex_runtime.check_model_directory(cached)
            shutil.copytree(cached, model)
            return
        if self.offline:
            raise ValueError("Offline setup requires the checkout's previously admitted model cache")
        self.phase(home, "install-model", self.worker(runtime, "model", home, core), online_model=True)
        staging = checked_path(self.base, "models/" + key + "." + home.name)
        shutil.copytree(model, staging)
        cocoindex_runtime.check_model_directory(staging)
        staging.replace(cached)

    def install(self, home: Path) -> None:
        home.mkdir(mode=0o700)
        archive, core = self.cached("source", home), self.cached("core", home)
        source.prepare(ROOT, archive, home / "source")
        version = self.linux["python_version"]
        python_dir = checked_path(self.base, "pythons")
        self.phase(
            home,
            "provision-python",
            self.command("python", "install", "--no-bin", "--install-dir", python_dir, version),
        )
        interpreter = checked_path(
            python_dir, f"cpython-{version}-linux-x86_64-gnu/bin/python{version.rsplit('.', 1)[0]}"
        )
        for name in ("build", "runtime"):
            self.phase(
                home,
                "create-" + name,
                [interpreter, "-I", "-B", "-m", "venv", "--copies", "--without-pip", home / name],
            )
        build, runtime = home / "build/bin/python", home / "runtime/bin/python"
        self.sync(home, "build-dependencies", build, ROOT / INPUTS / "requirements-build.txt")
        self.phase(
            home,
            "build-wheel",
            [
                build,
                "-I",
                "-B",
                "-m",
                "build",
                "--wheel",
                "--no-isolation",
                "--outdir",
                home / "wheel",
                home / "source",
            ],
        )
        source.prepare(ROOT, archive, home / "source", check=True)
        candidate = checked_path(home, "wheel/" + self.source["qualified_wheel_name"])
        admission = home / "admission"
        linux.prepare(ROOT, candidate, core, admission, check=False, installed=False)
        self.sync(
            home,
            "runtime-dependencies",
            runtime,
            "--find-links",
            admission,
            "--find-links",
            core.parent,
            admission / "requirements.txt",
            ROOT / INPUTS / "requirements-bootstrap.txt",
        )
        self.model(home, runtime, core)
        write_json(checked_path(home, "installation.json"), self.receipt(home))

    def sync(self, home: Path, name: str, python: Path, *args: str | Path) -> None:
        self.phase(
            home,
            name,
            self.command(
                "pip",
                "sync",
                "--python",
                python,
                "--no-python-downloads",
                "--require-hashes",
                "--only-binary=:all:",
                "--index-url",
                "https://pypi.org/simple",
                "--link-mode",
                "copy",
                *args,
            ),
        )

    def receipt(self, home: Path) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "identity": self.identity,
            "profile": home.name,
            "python_version": self.linux["python_version"],
            "uv_version": self.uv_version,
        }

    def verify(self, home: Path, transaction: Path) -> dict[str, Any]:
        installed = json.loads(checked_path(home, "installation.json").read_bytes())
        if installed != self.receipt(home) or type(installed["schema_version"]) is not int:
            raise ValueError("The provider installation receipt differs from its admitted inputs")
        runtime = checked_path(home, "runtime/bin/python")
        core = self.cached("core")
        output = self.phase(transaction, "verify-runtime", self.worker(runtime, "verify", home, core))
        self.phase(
            transaction,
            "pip-check",
            self.command("pip", "check", "--python", runtime, "--no-python-downloads", offline=True),
        )
        if owned.input_identity(ROOT, IDENTITY_FILES) != self.identity:
            raise ValueError("Provider setup inputs changed during verification")
        result = json.loads(output.read_bytes())
        if result.get("ok") is not True:
            raise ValueError("The provider runtime did not return a successful verification receipt")
        return result

    def prepare(self, *, install: bool) -> dict[str, Any]:
        guard = checked_path(self.base, "setup.lock")
        if (
            self.base.exists()
            and not checked_path(self.base, "owner.json").exists()
            and any(path.name != "setup.lock" for path in self.base.iterdir())
            and not guard.exists()
        ):
            raise ValueError("Refusing to adopt an unowned provider cache")
        self.base.mkdir(mode=0o700, parents=True, exist_ok=True)
        with setup_lock(guard) as lock_fd:
            self.lock_fd = lock_fd
            try:
                return self.prepare_locked(install=install)
            finally:
                self.lock_fd = None

    def prepare_locked(self, *, install: bool) -> dict[str, Any]:
        admit_owner(self.base, ROOT, PROVIDER)
        transaction = checked_path(self.base, "transactions/" + uuid.uuid4().hex[:12])
        transaction.mkdir(mode=0o700, parents=True)
        output = self.phase(transaction, "uv-version", [self.uv, "--version"], timeout=10)
        if output.read_text(encoding="utf-8").split()[:2] != ["uv", self.uv_version]:
            raise ValueError(f"CocoIndex setup requires uv {self.uv_version}")
        pointer = checked_path(self.base, "active.json")
        recovering = pointer.exists()
        if recovering:
            raw = pointer.read_bytes()
            try:
                home = active_profile(self.base, self.identity, json.loads(raw))
                return self.result(home, transaction, self.verify(home, transaction), installed=False, recovered=False)
            except (OSError, ValueError, KeyError, TypeError) as error:
                if not install:
                    raise
                (transaction / "rejected-pointer.json.txt").write_bytes(raw)
                write_json(transaction / "rejected-profile.json", {"failure": str(error)[:4096]})
        if not install:
            raise ValueError("No active Linux provider profile. Run setup first.")
        home = checked_path(self.base, "profile-" + uuid.uuid4().hex[:12])
        self.install(home)
        result = self.verify(home, transaction)
        write_json(pointer, {key: self.receipt(home)[key] for key in ("schema_version", "identity", "profile")})
        return self.result(home, transaction, result, installed=True, recovered=recovering)

    @staticmethod
    def result(
        home: Path, transaction: Path, verified: dict[str, Any], *, installed: bool, recovered: bool
    ) -> dict[str, Any]:
        return {
            **verified,
            "home": str(home),
            "python": str(home / "runtime/bin/python"),
            "diagnostics": str(transaction),
            "newly_installed": installed,
            "recovered_previous_profile": recovered,
        }


def worker(args: list[str]) -> int:
    action, selected, argument = args
    if action == "download":
        name = "source.json" if selected == "source" else "linux.json"
        download(json.loads((ROOT / INPUTS / name).read_bytes()), selected, owned.home_path(ROOT, Path(argument)))
        return 0
    home = owned.home_path(ROOT, Path(selected))
    if Path(sys.prefix).resolve() != checked_path(home, "runtime"):
        raise ValueError("The Linux verification worker requires its owned runtime")
    pin = json.loads((ROOT / INPUTS / "source.json").read_bytes())
    candidate = checked_path(home, "wheel/" + pin["qualified_wheel_name"])
    core = owned.home_path(ROOT, Path(argument))
    result = linux.prepare(ROOT, candidate, core, home / "admission", check=True, installed=True)
    if action == "model":
        result.update(cocoindex_runtime.install_model(home))
    else:
        result.update(cocoindex_runtime.check_model(home))
    print(json.dumps(result, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``setup_cocoindex_linux.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("setup", "check"))
    parser.add_argument("--uv", type=Path, help="Trusted uv executable. Defaults to uv on PATH.")
    parser.add_argument("--offline", action="store_true", help="Use only existing checkout-owned caches.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Set up or verify the checkout-owned Linux CPU provider.

    Parameters
    ----------
    argv : list[str] or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero for successful setup or verification; one for a handled failure. The private worker returns its own status.
        The normal setup or check command prints the result as JSON.

    Raises
    ------
    SystemExit
        If argparse displays help or rejects the normal command arguments.
    """
    arguments = sys.argv[1:] if argv is None else argv
    if arguments[:1] == ["_worker"]:
        return worker(arguments[1:])
    parser = build_parser()
    args = parser.parse_args(arguments)
    try:
        require_linux()
        uv = args.uv or shutil.which("uv")
        if uv is None:
            raise ValueError("Install the pinned uv prerequisite or select it with --uv")
        result = Setup(Path(uv), offline=args.offline).prepare(install=args.command == "setup")
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
        result = {"ok": False, "errors": [str(error)]}
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
