"""Inside one isolated TestGenEval testbed, run one unmodified draft with its original project."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

packet = Path("/tmp/benchmark-inputs")
project = Path("/workspace/project")
task = json.loads((packet / "task.json").read_bytes())
spec = json.loads((packet / "working-source.json").read_bytes())
draft = project / task["test_file"]
base = Path(os.environ["REPO_DIR"])
env_name = os.environ["TESTBED_NAME"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args, **kwargs):
    return subprocess.check_output(["git", "-C", str(project), *args], timeout=30, **kwargs).decode().strip()


def check_blobs(expected):
    for path, digest in expected.items():
        if git("hash-object", "--", path) != digest:
            raise ValueError("Unexpected project source")


def prepare():
    if str(base) != spec["original_path"] or env_name != spec["testbed"]:
        raise ValueError("Wrong testbed")
    os.environ.update(HOME="/tmp", XDG_CACHE_HOME="/tmp/cache", PYTHONDONTWRITEBYTECODE="1")
    project.mkdir()
    git("clone", "--shared", "--no-checkout", "--", str(base), ".")
    git("checkout", "--detach", task["base_commit"])
    check_blobs(spec["expected_before_publisher_apply"])
    patch = task["patch"].encode()
    if hashlib.sha256(patch).hexdigest() != spec["original_patch_sha256"]:
        raise ValueError("Wrong patch")
    git("apply", "-", input=patch)
    check_blobs(spec["expected_after_publisher_apply"])
    expected = spec["expected_after_publisher_apply"].copy()
    if "fault" in task:
        fault = task["fault"]
        name = task["code_file"]
        source = project / name
        source.resolve().relative_to(project)
        if expected[name] != fault["source"]:
            raise ValueError("Wrong fault target")
        lines = source.read_bytes().splitlines(keepends=True)
        index = fault["line"] - 1
        find = fault["original"].encode()
        if lines[index].count(find) != 1:
            raise ValueError("Missing target")
        lines[index] = lines[index].replace(find, fault["replacement"].encode())
        source.write_bytes(b"".join(lines))
        expected[name] = fault["mutant"]
        check_blobs(expected)
    draft.resolve().relative_to(project)
    draft.write_bytes((packet / "draft.py").read_bytes())
    before = sha(draft)
    if before != task["draft_sha256"]:
        raise ValueError("Wrong submission")
    os.environ["PYTHONPATH"] = os.pathsep.join([str(project / "src"), str(project)])
    child = subprocess.run(
        ["conda", "run", "-n", env_name, "python", "-B", __file__, "pytest"],
        cwd=project,
        timeout=90,
        check=False,
    )
    if before != sha(draft) or before != sha(packet / "draft.py"):
        raise ValueError("Submission changed")
    check_blobs(expected)
    return child.returncode


class Items:
    def __init__(self):
        self.by_id = {}

    def pytest_collection_finish(self, session):
        for item in session.items:
            if item.nodeid in self.by_id:
                raise ValueError("Duplicate node")
            self.by_id[item.nodeid] = []

    def pytest_runtest_logreport(self, report):
        outcome = report.outcome
        if hasattr(report, "wasxfail"):
            outcome = "xpassed" if report.passed else "xfailed"
        self.by_id[report.nodeid].append(report.when + "." + outcome)

    def report(self):
        return [[hashlib.sha256(key.encode()).hexdigest(), values] for key, values in self.by_id.items()]


def observe():
    import runpy
    from importlib.util import find_spec

    import pytest

    module = task["code_file"].split("/")[0]
    origin = Path(find_spec(module).origin).resolve()
    origin.relative_to(project)
    observer = runpy.run_path(str(packet / "observer.py"))["DraftFeedback"](draft)
    items = Items()
    status = pytest.main(
        ["--tb=no", "-rN", "-q", "-p", "no:cacheprovider", task["test_file"]], plugins=[observer, items]
    )
    result = {
        "draft_sha256": sha(draft),
        "task": task["id"],
        "python": sys.version.split()[0],
        "pytest": pytest.__version__,
        "import_origin": str(origin.relative_to(project)),
        "summary": dict(observer.summary(status), items=items.report()),
    }
    print("INTACT " + json.dumps(result, sort_keys=True), flush=True)
    return int(status)


if __name__ == "__main__":
    raise SystemExit(observe() if sys.argv[1:] == ["pytest"] else prepare())
