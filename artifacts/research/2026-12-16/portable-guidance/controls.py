"""Replay the source selection, paired regression and timing scope controls offline."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import timeit
import xml.etree.ElementTree as ET
from pathlib import Path


def require(ok):
    if not ok:
        raise ValueError("Unexpected control outcome")


def search(root):
    git = shutil.which("git")
    require(git is not None)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    workspace = root / "fixture"
    workspace.mkdir()
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
    )

    def run(*args):
        return subprocess.run(
            [git, "-c", "core.autocrlf=false", "-c", "core.fsmonitor=false", *args],
            env=env,
            cwd=workspace,
            capture_output=True,
            timeout=10,
        )

    require(run("init", "--quiet", "--template=", ".").returncode == 0)
    source = workspace / "src"
    source.mkdir()
    (workspace / ".gitignore").write_bytes(b"private.txt\n")
    api = source / "api.txt"
    api.write_bytes(b"get.value\n--limit\n")
    (source / "other.txt").write_bytes(b"get_value\n")
    require(run("add", "--", ".gitignore", "src").returncode == 0)

    def matches(*args):
        return run("grep", "-l", "--no-color", *args, "--", "src")

    name = "src/api.txt"

    def files(result):
        require(result.returncode in (0, 1) and not result.stderr)
        names = sorted(result.stdout.decode().splitlines())
        require(bool(names) == (result.returncode == 0))
        return names

    before = files(matches("-F", "-e", "get.value"))
    require(before == [name])
    api.write_bytes(b"--limit\nget.new\n")
    (source / "local.txt").write_bytes(b"get.value\n")
    (source / "private.txt").write_bytes(b"get.value\n")
    rows = {}
    for label, flags, term, expected in [
        ("literal", ["-F"], "get.value", []),
        ("pattern", ["-E"], "get.value", ["src/other.txt"]),
        ("staged", ["--cached", "-F"], "get.value", [name]),
        ("untracked", ["--untracked", "-F"], "get.value", ["src/local.txt"]),
        ("leading_dash", ["-F"], "--limit", [name]),
        ("changed", ["-F"], "get.new", [name]),
        ("missing", ["--untracked", "-F"], "unknown", []),
    ]:
        result = matches(*flags, "-e", term)
        actual = files(result)
        require(actual == expected)
        rows[label] = dict(paths=actual, status=result.returncode)
    invalid = matches("-E", "-e", "[")
    require(invalid.returncode not in (0, 1) and invalid.stderr)
    return dict(initial=before, after=rows, invalid_pattern=invalid.returncode)


CASES = """
import os
from contextlib import nullcontext
import pytest

def direct(n):
    if n < 0:
        raise ValueError("negative count")
    return n + int(os.environ["MODE"]=="shared" and n==0)

def batch(n):
    return direct(n) + int(os.environ["MODE"]=="wrapper" and n==0)

@pytest.mark.parametrize("route",[direct,batch],ids=["direct","batch"])
@pytest.mark.parametrize("n",[-1,0,1],ids=["negative","zero","one"])
def test_count(route,n):
    outcome = pytest.raises(ValueError,match="^negative count$") if n<0 else nullcontext()
    with outcome:
        assert route(n)==n
"""


def regressions(root):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "PYTHON"))}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    (root / "test_count.py").write_text(CASES, encoding="utf-8")
    (root / "pytest.ini").write_bytes(b"[pytest]\n")
    groups = {}
    for mode, expected in [("clean", []), ("shared", ["zero-batch", "zero-direct"]), ("wrapper", ["zero-batch"])]:
        out = root / (mode + ".xml")
        run = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "pytest",
                "-p",
                "no:cacheprovider",
                "-q",
                "--junitxml",
                str(out),
                "test_count.py",
            ],
            cwd=root,
            env={**env, "MODE": mode},
            capture_output=True,
            timeout=25,
        )
        require(run.returncode == int(bool(expected)) and not run.stderr)
        tests = ET.parse(out).findall(".//testcase")
        require(
            len(tests) == 6 and not any(t.find("error") is not None or t.find("skipped") is not None for t in tests)
        )
        ids = [t.get("name").removeprefix("test_count[").removesuffix("]") for t in tests]
        require(set(ids) == {f"{n}-{r}" for n in ("negative", "zero", "one") for r in ("direct", "batch")})
        failed = sorted(key for t, key in zip(tests, ids, strict=True) if t.find("failure") is not None)
        require(failed == expected)
        groups[mode] = dict(collected=sorted(ids), failed=failed, exit_code=run.returncode)
    return groups


def timing():
    events = []

    def prepare():
        events.append("setup")
        return fixture.copy()

    def operation(data):
        events.append("call")
        total = variants[0](data)
        require(total == expected)
        return total

    expected = 6
    variants = [lambda values: sum(values), lambda values: sum(set(values))]
    fixture = [1, 1, 2, 2]
    allowed = [f(fixture) == expected for f in variants]
    require(allowed == [True, False])
    records = []
    for included in (False, True):
        events.clear()
        timer = timeit.Timer(
            "operation(prepare())" if included else "operation(data)",
            setup="pass" if included else "data=prepare()",
            globals=locals(),
        )
        elapsed = timer.repeat(repeat=3, number=5)
        require(len(elapsed) == 3 and events.count("call") == 15 and events.count("setup") == (15 if included else 3))
        records.append(dict(setup_inside_timer=included, setup_calls=events.count("setup"), calls=events.count("call")))
    return dict(parity=allowed, scope=records)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as raw:
        temp = Path(raw).resolve()
        result = dict(search=search(temp), tests=regressions(temp), timing=timing())
    require(not temp.exists())
    print(json.dumps(result, indent=2, sort_keys=True))
