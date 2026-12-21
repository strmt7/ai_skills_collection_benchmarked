"""Behavior checks for Python selection and settings guidance."""

from __future__ import annotations

import json
import os
import py_compile
import runpy
import subprocess
import sys
import textwrap
import traceback
from collections import defaultdict
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import SimpleNamespace

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "included/improved/skills"
CHECKER = SKILLS / "pytest-split-coverage/scripts/partition.py"
EXAMPLE = SKILLS / "python-config-precedence/examples/settings.py"


def invoke(workspace, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return subprocess.run(
        [sys.executable, "-B", "-I", str(CHECKER), *args],
        cwd=workspace,
        env=env,
        timeout=45,
        capture_output=True,
        text=True,
    )


def test_disjoint_selection_requires_case_identity_and_preserves_parameters(tmp_path):
    project = tmp_path / "demo Ω"
    project.mkdir()
    (project / "pytest.ini").write_text("[pytest]\nmarkers =\n local\n service\n", encoding="utf-8")
    (project / "test_jobs.py").write_text(
        """from pathlib import Path
import pytest

@pytest.mark.parametrize("value", [1, 2], ids=["alpha", "beta"])
@pytest.mark.local
def test_compute(value):
    Path("ran").touch()

@pytest.mark.local
@pytest.mark.service
def test_shared(): pass

@pytest.mark.service
def test_remote(): pass

def test_other(): pass
""",
        encoding="utf-8",
    )
    for name, expr in [("all", ""), ("left", "local"), ("right", "service"), ("rest", "not local")]:
        result = invoke(project, "reference" if name == "all" else "capture", name, "--", "-q", "-m", expr)
        assert result.returncode == 0, (result.stdout, result.stderr)
    assert not (project / "ran").exists()
    assert json.loads((project / "left").read_bytes()) == [
        "test_jobs.py::test_compute[alpha]",
        "test_jobs.py::test_compute[beta]",
        "test_jobs.py::test_shared",
    ]
    failed = invoke(project, "check", "all", "left", "right")
    assert failed.returncode == 1
    assert json.loads(failed.stdout) == {
        "ok": False,
        "expected": 5,
        "selected": 5,
        "missing": ["test_jobs.py::test_other"],
        "overlap": ["test_jobs.py::test_shared"],
        "unexpected": [],
    }
    clean = invoke(project, "check", "all", "left", "rest")
    assert clean.returncode == 0 and json.loads(clean.stdout)["ok"]


@pytest.mark.parametrize("defect", ["addopts", "silent", "skip", "replace"])
def test_reference_rejects_an_incomplete_inventory(tmp_path, defect):
    config = "[pytest]\n"
    if defect == "addopts":
        config += "addopts = -k 'not extra'\n"
    (tmp_path / "pytest.ini").write_text(config, encoding="utf-8")
    (tmp_path / "test_main.py").write_bytes(b"def test_primary(): pass\n")
    case = b"def test_extra(): pass\n"
    if defect == "skip":
        case = b"import pytest\npytest.skip('unavailable', allow_module_level=True)\n" + case
    (tmp_path / "test_more.py").write_bytes(case)
    if defect in ("silent", "replace"):
        change = (
            "items.pop()"
            if defect == "silent"
            else "items[0] = pytest.Function.from_parent(items[0].parent, name='replacement', callobj=items[0].obj)"
        )
        (tmp_path / "conftest.py").write_text(
            f"import pytest\ndef pytest_collection_modifyitems(items): {change}\n", encoding="utf-8"
        )
    result = invoke(tmp_path, "reference", "baseline")
    assert result.returncode == 2 and "collection" in result.stderr, result.stdout + result.stderr
    assert not (tmp_path / "baseline").exists()
    if defect == "skip":
        result = invoke(tmp_path, "capture", "job")
        assert result.returncode == 2 and "collectors" in result.stderr
        assert not (tmp_path / "job").exists()


@pytest.mark.parametrize("action", ["reference", "capture"])
@pytest.mark.parametrize("hook", ["pytest_collection_modifyitems", "pytest_collection_finish"])
def test_successful_exit_during_collection_cannot_publish_partial_selection(tmp_path, action, hook):
    (tmp_path / "test_jobs.py").write_bytes(b"def test_left(): pass\ndef test_right(): pass\n")
    (tmp_path / "conftest.py").write_text(
        f"import pytest\ndef {hook}(session):\n    pytest.exit('stop before final selection', returncode=0)\n",
        encoding="utf-8",
    )
    result = invoke(tmp_path, action, "--with-sources", "snapshot")
    assert result.returncode == 2 and "collection" in result.stderr, result.stdout + result.stderr
    assert not (tmp_path / "snapshot").exists()


@pytest.mark.parametrize("action", ["reference", "capture"])
def test_session_cleanup_cannot_rewrite_completed_selection(tmp_path, action):
    (tmp_path / "test_jobs.py").write_bytes(b"def test_left(): pass\ndef test_right(): pass\n")
    (tmp_path / "conftest.py").write_text(
        "import pytest\n@pytest.hookimpl(tryfirst=True)\ndef pytest_sessionfinish(session): session.items.pop()\n",
        encoding="utf-8",
    )
    result = invoke(tmp_path, action, "snapshot")
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads((tmp_path / "snapshot").read_bytes()) == ["test_jobs.py::test_left", "test_jobs.py::test_right"]


@pytest.mark.parametrize("action", ["reference", "capture"])
@pytest.mark.parametrize("change", ["replace", "path"])
def test_collection_rejects_reassigned_ids_even_with_matching_source_hashes(tmp_path, action, change):
    (tmp_path / "pytest.ini").write_bytes(b"[pytest]\n")
    (tmp_path / "test_jobs.py").write_bytes(b"def test_left(): pass\ndef test_right(): pass\n")
    edit = (
        "items[0] = pytest.Function.from_parent(left.parent, name=left.name, callobj=right.obj)"
        if change == "replace"
        else "left.path = left.path.with_name('conftest.py')"
    )
    (tmp_path / "conftest.py").write_text(
        f"import pytest\ndef pytest_collection_modifyitems(items):\n    left, right = items\n    {edit}\n",
        encoding="utf-8",
    )
    result = invoke(tmp_path, action, "--with-sources", "snapshot")
    assert result.returncode == 2 and "collection" in result.stderr, result.stdout + result.stderr
    assert not (tmp_path / "snapshot").exists()


def test_swapping_labels_cannot_preserve_a_collection(tmp_path):
    class Item:
        def __init__(self, nodeid):
            self.nodeid = nodeid
            self.path = tmp_path / "test_jobs.py"

    left, right = Item("test_jobs.py::test_left"), Item("test_jobs.py::test_right")
    observer = runpy.run_path(str(CHECKER))["Selection"]()
    observer.pytest_itemcollected(left)
    observer.pytest_itemcollected(right)
    left.nodeid, right.nodeid = right.nodeid, left.nodeid
    observer.snapshot(SimpleNamespace(items=[right, left]))
    with pytest.raises(ValueError, match="relabeled"):
        observer.checked([])


@pytest.mark.parametrize("alias", ["same", "hardlink"])
def test_reference_cannot_double_as_a_job(tmp_path, alias):
    full = tmp_path / "full"
    full.write_bytes(b'["test_jobs.py::test_left"]')
    job = full
    if alias == "hardlink":
        job = tmp_path / "job"
        job.hardlink_to(full)
    result = invoke(tmp_path, "check", full, job)
    assert result.returncode == 2 and "reference" in result.stderr


def test_reference_checks_known_cases_even_when_files_are_ignored(tmp_path):
    (tmp_path / "pytest.ini").write_bytes(b"[pytest]\n")
    (tmp_path / "test_main.py").write_bytes(b"def test_primary(): pass\n")
    (tmp_path / "test_extra.py").write_bytes(
        b"import pytest\n@pytest.mark.parametrize('i',[1, 2])\ndef test_extra(i): assert False\n"
    )
    args = ("reference", "--require", "test_main.py::test_primary", "--require", "test_extra.py::test_extra[2]")
    missing = invoke(tmp_path, *args, "missing", "--", "--ignore=test_extra.py")
    assert missing.returncode == 2 and "test_extra.py::test_extra[2]" in missing.stderr
    assert not (tmp_path / "missing").exists()
    complete = invoke(tmp_path, *args, "complete")
    assert complete.returncode == 0, complete.stdout + complete.stderr
    assert len(json.loads((tmp_path / "complete").read_bytes())) == 3


def test_reference_allows_reordering_without_running_bodies(tmp_path):
    (tmp_path / "pytest.ini").write_bytes(b"[pytest]\n")
    (tmp_path / "conftest.py").write_bytes(b"def pytest_collection_modifyitems(items): items.reverse()\n")
    (tmp_path / "test_jobs.py").write_bytes(b"def test_first(): assert False\ndef test_last(): assert False\n")
    result = invoke(tmp_path, "reference", "baseline")
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads((tmp_path / "baseline").read_bytes()) == ["test_jobs.py::test_last", "test_jobs.py::test_first"]


@pytest.mark.parametrize("action", ["reference", "capture"])
def test_collection_reads_the_current_parameter_source(tmp_path, action):
    (tmp_path / "pytest.ini").write_bytes(b"[pytest]\n")
    (tmp_path / "test_jobs.py").write_bytes(
        b"import pytest\nfrom counts import N\n@pytest.mark.parametrize('i',range(N))\ndef test_case(i): assert False\n"
    )
    module = tmp_path / "counts.py"
    stamp = 1_700_000_000
    module.write_bytes(b"N = 1\n")
    os.utime(module, (stamp, stamp))
    cache = tmp_path / "__pycache__" / f"counts.{sys.implementation.cache_tag}.pyc"
    py_compile.compile(
        str(module), cfile=str(cache), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP
    )
    prior = cache.read_bytes()
    module.write_bytes(b"N = 2\n")
    os.utime(module, (stamp, stamp))
    result = invoke(tmp_path, action, "selected")
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads((tmp_path / "selected").read_bytes()) == [
        "test_jobs.py::test_case[0]",
        "test_jobs.py::test_case[1]",
    ]
    assert cache.read_bytes() == prior


def test_incomplete_collection_never_supplies_a_selection(tmp_path):
    (tmp_path / "pytest.ini").write_bytes(b"[pytest]\n")
    item = tmp_path / "test_demo.py"
    item.write_bytes(b"def test_ok(): pass\n")
    old = tmp_path / "previous"
    old.write_bytes(b"original")
    assert invoke(tmp_path, "capture", old).returncode != 0
    assert old.read_bytes() == b"original"
    assert invoke(tmp_path, "capture", "empty", "--", "-k", "absent").returncode == 5
    assert not (tmp_path / "empty").exists()
    item.write_bytes(b"def test_broken(:\n")
    assert invoke(tmp_path, "capture", "invalid").returncode != 0
    assert not (tmp_path / "invalid").exists()


@pytest.mark.parametrize("bad", [[], ["a", "a"], [1], [""], "a", {"node": "a"}])
def test_ambiguous_collections_are_rejected(bad):
    checker = runpy.run_path(str(CHECKER))
    with pytest.raises(ValueError):
        checker["validate"](bad)


def test_checks_are_independent_of_order_and_report_unexpected_nodes(tmp_path):
    full, part = tmp_path / "full", tmp_path / "part"
    full.write_bytes(b'["second","first"]')
    part.write_bytes(b'["first","second","other"]')
    report = runpy.run_path(str(CHECKER))["compare"](full, [part])
    assert report["unexpected"] == ["other"] and not report["missing"] and not report["ok"]


@pytest.mark.parametrize("action", ["reference", "capture"])
@pytest.mark.parametrize("stage", ["import", "selection"])
def test_source_change_with_stable_ids_size_and_timestamp_invalidates_capture(tmp_path, action, stage):
    source = tmp_path / "test_api.py"
    rewrite = (
        "from pathlib import Path\n"
        "import os\n"
        "path = Path(__file__).with_name('test_api.py')\n"
        "stamp = path.stat().st_mtime_ns\n"
        "path.write_bytes(path.read_bytes().replace(b'1 == 1', b'1 == 0'))\n"
        "os.utime(path, ns=(stamp, stamp))\n"
    )
    if stage == "selection":
        (tmp_path / "conftest.py").write_text(
            "def pytest_collection_modifyitems(items):\n" + textwrap.indent(rewrite, "    "), encoding="utf-8"
        )
    source.write_bytes(((rewrite if stage == "import" else "") + "def test_value(): assert 1 == 1\n").encode())
    old = source.stat()
    result = invoke(tmp_path, action, "--with-sources", "selected.json", "--", "-q")
    assert b"assert 1 == 0" in source.read_bytes()
    assert (source.stat().st_size, source.stat().st_mtime_ns) == (old.st_size, old.st_mtime_ns)
    assert result.returncode == 2 and "changed during collection" in result.stderr
    assert not (tmp_path / "selected.json").exists()


def test_source_checks_read_one_file_twice_for_many_cases(tmp_path, monkeypatch):
    checker = runpy.run_path(str(CHECKER))
    path = tmp_path / "test_api.py"
    path.write_bytes(b"def test_ok(): pass\n")
    collector = SimpleNamespace(path=path)
    calls = []
    digest = checker["file_digest"]

    def observe(file):
        calls.append(file)
        return digest(file)

    fingerprint = checker["fingerprint"]
    monkeypatch.setitem(fingerprint.__globals__, "file_digest", observe)
    checker["Selection"]().pytest_collectstart(collector)
    assert not calls
    observer = checker["Selection"](with_sources=True)
    observer.pytest_collectstart(collector)
    observer.pytest_collectstart(collector)
    nodes = [f"test_api.py::test_ok[{i}]" for i in range(100)]
    rows = fingerprint(nodes, [path] * len(nodes), observer.initial)
    assert calls == [path, path]
    assert rows == [(node, observer.initial[path]) for node in nodes]
    with pytest.raises(ValueError, match="No initial"):
        fingerprint(["other"], [path], {})
    path.unlink()
    with pytest.raises(ValueError, match="changed during collection"):
        fingerprint(["missing"], [path], observer.initial)


def test_source_comparison_across_checkouts(tmp_path):
    for name, limit in [("reference", 7), ("same", 7), ("changed", 8)]:
        project = tmp_path / (name + " Ω")
        project.mkdir()
        (project / "test_api.py").write_bytes(
            f"def test_limit(): assert 3 < {limit}\ndef test_low(): assert 0 < 2\n".encode()
        )
        action = "reference" if name == "reference" else "capture"
        result = invoke(project, action, "--with-sources", tmp_path / name, "--", "-q")
        assert result.returncode == 0, result.stderr
    assert (tmp_path / "same").read_bytes() == (tmp_path / "reference").read_bytes()
    assert invoke(tmp_path, "check", "reference", "same").returncode == 0
    changed = invoke(tmp_path, "check", "reference", "changed")
    assert changed.returncode == 1
    assert json.loads(changed.stdout)["changed_sources"] == ["test_api.py::test_limit", "test_api.py::test_low"]
    (tmp_path / "legacy").write_bytes(b'["test_api.py::test_limit","test_api.py::test_low"]')
    for full, part in [("legacy", "same"), ("reference", "legacy")]:
        result = invoke(tmp_path, "check", full, part)
        assert result.returncode == 2 and "--with-sources" in result.stderr


@pytest.mark.parametrize(
    "bad", [[["node", "x"]], [["node", "a" * 64], "other"], [["node", "a" * 64], ["node", "b" * 64]]]
)
def test_invalid_source_pairs(tmp_path, bad):
    path = tmp_path / "part"
    path.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        runpy.run_path(str(CHECKER))["read"](path)


@pytest.mark.parametrize(
    "args,env,expected",
    [
        ([], {}, {"enabled": False, "retries": 4}),
        ([], {"JOB_ENABLED": "yes", "JOB_RETRIES": "0"}, {"enabled": True, "retries": 0}),
        (["--enable"], {"JOB_ENABLED": "", "JOB_RETRIES": "3"}, {"enabled": True, "retries": 3}),
        (["--disable", "--retries=0"], {"JOB_ENABLED": "yes", "JOB_RETRIES": "bad"}, {"enabled": False, "retries": 0}),
    ],
)
def test_job_command_resolves_each_field_independently(tmp_path, args, env, expected):
    config = tmp_path / "jobs Ω.ini"
    config.write_text("[DEFAULT]\nenabled=yes\nretries=4\n[job]\nenabled=no\n", encoding="utf-8-sig")
    inherited = {key: value for key, value in os.environ.items() if key.upper() not in {"JOB_ENABLED", "JOB_RETRIES"}}
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(EXAMPLE), "--config", config.name, *args],
        cwd=tmp_path,
        env=inherited | env,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == expected


@pytest.mark.parametrize("args", [["--enable", "--disable"], ["--ret", "1"], ["--retries="], ["--retries=11"]])
def test_invalid_command_cannot_fall_back_to_valid_environment(tmp_path, args):
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(EXAMPLE), *args],
        cwd=tmp_path,
        env=dict(os.environ, JOB_RETRIES="3", JOB_ENABLED="yes"),
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 2 and not result.stdout and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "args",
    [
        ["unpublished-value"],
        ["--retries", "0", "unpublished-value"],
        ["--enable=unpublished-value"],
        ["--ret=unpublished-value"],
        ["--", "unpublished-value"],
    ],
)
def test_command_syntax_errors_do_not_echo_arguments(tmp_path, args):
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(EXAMPLE), *args],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 2 and not result.stdout
    assert "unpublished-value" not in result.stderr
    assert "--help" in result.stderr and "--retries" in result.stderr


def test_command_masks_only_values_and_leaves_shadowed_environment_unread(tmp_path):
    class NoReads(dict):
        def get(self, *args):
            pytest.fail("A masked variable was read")

    parse = runpy.run_path(str(EXAMPLE))["parse_settings"]
    config = tmp_path / "jobs.ini"
    args = ["--config", str(config), "--disable", "--retries", "0"]
    with pytest.raises(FileNotFoundError):
        parse(args, NoReads())
    config.write_bytes(b"malformed")
    with pytest.raises(ValueError, match="syntax"):
        parse(args, NoReads())
    config.write_bytes(b"[job]\nenabled=invalid\nretries=invalid\n")
    settings = parse(args, NoReads())
    assert settings.enabled is False and settings.retries == 0
    with pytest.raises(ValueError, match="--retries") as failure:
        parse([*args[:-1], "unpublished-value"], NoReads())
    assert "unpublished-value" not in str(failure.value)


def test_higher_priority_false_and_zero_are_values(tmp_path):
    path = tmp_path / "job Ω.ini"
    path.write_text("[DEFAULT]\nretries=9\nenabled=no\n[job]\nretries=1\n", encoding="utf-8")
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    defaults = load(None, {})
    assert (defaults.enabled, defaults.retries) == (True, 2)
    base = load(path, {})
    assert base.enabled is False and base.retries == 1
    forced = load(path, {"JOB_ENABLED": " ON ", "JOB_RETRIES": "0"})
    assert forced.enabled is True and forced.retries == 0
    assert load(None, {"JOB_ENABLED": "False"}).enabled is False
    path.write_text("[DEFAULT]\nretries=4\n", encoding="utf-8")
    assert load(path, {}).retries == 4
    assert load(path, {"JOB_RETRIES": "10"}).retries == 10
    assert base.retries == 1


@pytest.mark.parametrize(
    "field,invalid",
    [
        ("ENABLED", ""),
        ("ENABLED", "maybe"),
        ("RETRIES", "-1"),
        ("RETRIES", "11"),
        ("RETRIES", "000"),
        ("RETRIES", "１"),
        ("RETRIES", "  "),
        ("RETRIES", "1.5"),
    ],
)
def test_invalid_override_never_falls_through_to_defaults(field, invalid):
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    with pytest.raises(ValueError, match="JOB_" + field):
        load(None, {"JOB_" + field: invalid})


def test_missing_and_invalid_files_are_distinct(tmp_path):
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    path = tmp_path / "missing.ini"
    with pytest.raises(FileNotFoundError):
        load(path, {})
    path.write_text("[job]\nenabled=invalid\n", encoding="utf-8")
    with pytest.raises(ValueError, match="enabled"):
        load(path, {})
    assert load(path, {"JOB_ENABLED": "no"}).enabled is False


@pytest.mark.parametrize("signature", [b"", b"\xef\xbb\xbf"])
def test_utf8_signature_does_not_change_precedence(tmp_path: Path, signature: bytes) -> None:
    path = tmp_path / "jobs.ini"
    path.write_bytes(signature + b"[DEFAULT]\r\nenabled=no\r\n[job]\r\nretries=8\r\n")
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    result = load(path, {"JOB_RETRIES": "0"})
    assert (result.enabled, result.retries) == (False, 0)


@pytest.mark.parametrize("content", [b"\xef", b"\xef\xbb", b"[job]\n; unpublished-value\xff", b"\xff\xfe[job]"])
def test_invalid_utf8_cannot_load_defaults_or_be_masked_by_overrides(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "jobs.ini"
    path.write_bytes(content)
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    for env in ({}, {"JOB_ENABLED": "true", "JOB_RETRIES": "1"}):
        with pytest.raises(ValueError, match="INI.*UTF-8") as failure:
            load(path, env)
        assert "unpublished-value" not in "".join(traceback.format_exception(failure.value))


def test_settings_read_each_requested_override_once(tmp_path: Path) -> None:
    class RotatingEnvironment(Mapping[str, str]):
        def __getitem__(self, key: str) -> str:
            reads.append(key)
            return next(values[key])

        def __iter__(self) -> Iterator[str]:
            raise AssertionError("Unrelated environment entries must not be copied")

        def __len__(self) -> int:
            return len(values)

    reads: list[str] = []
    values = {"JOB_ENABLED": iter(("false", "true")), "JOB_RETRIES": iter(("0", "9"))}
    path = tmp_path / "jobs.ini"
    path.write_text("[job]\nenabled=yes\nretries=8\n", encoding="utf-8")
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    result = load(path, RotatingEnvironment())
    assert (result.enabled, result.retries) == (False, 0)
    assert reads == ["JOB_ENABLED", "JOB_RETRIES"]
    missing: defaultdict[str, str] = defaultdict(str)
    assert load(path, missing).retries == 8
    assert not missing


@pytest.mark.parametrize("value", [None, False, 0, b"0"])
def test_nontext_override_does_not_fall_back(value: object) -> None:
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    with pytest.raises(TypeError, match="JOB_RETRIES must be text"):
        load(None, {"JOB_RETRIES": value})


@pytest.mark.parametrize("section", ["DEFAULT", "job"])
def test_bad_ini_value_identifies_source_without_echoing_input(tmp_path: Path, section: str) -> None:
    path = tmp_path / "jobs.ini"
    path.write_text(f"[{section}]\nretries=unpublished-value\n", encoding="utf-8")
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    with pytest.raises(ValueError, match="INI.*retries") as failure:
        load(path, {})
    assert "unpublished-value" not in str(failure.value)
    assert load(path, {"JOB_RETRIES": "0"}).retries == 0


@pytest.mark.parametrize("text", ["unpublished-value", "[job]\nunpublished-value", "[job]\n[job]\nunpublished-value"])
def test_malformed_required_ini_still_fails_with_complete_environment(tmp_path: Path, text: str) -> None:
    path = tmp_path / "jobs.ini"
    path.write_text(text, encoding="utf-8")
    load = runpy.run_path(str(EXAMPLE))["load_settings"]
    with pytest.raises(ValueError, match="INI") as failure:
        load(path, {"JOB_ENABLED": "false", "JOB_RETRIES": "0"})
    assert "unpublished-value" not in "".join(traceback.format_exception(failure.value))
