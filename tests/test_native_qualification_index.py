from __future__ import annotations

import hashlib
import json
import os
import runpy
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from validate_native_qualification_index import DOCUMENT_BYTE_LIMIT, HISTORY, INDEX, ROOT, ledger_conflicts, validate


def test_recorded_review_ranges_merge_only_matching_source_bytes() -> None:
    script = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-02/publisher-report-review/census.py"
    covered_lines = runpy.run_path(str(script))["covered_lines"]
    records = [
        ("current", 1, 3),
        ("current", 3, 4),
        ("stale", 1, 9),
        ("current", 8, 8),
    ]
    assert covered_lines(records, "current", 10) == 5
    assert covered_lines(records, "unreviewed", 10) == 0
    with pytest.raises(ValueError, match="exact source line count"):
        covered_lines(records, "current", 7)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def qualified_history(tmp_path: Path) -> Path:
    (tmp_path / "module.py").write_bytes(b"new qualified implementation")
    (tmp_path / "stable.py").write_bytes(b"unchanged implementation")
    old = {
        "module.py": hashlib.sha256(b"old qualified implementation").hexdigest(),
        "stable.py": digest(tmp_path / "stable.py"),
    }
    current = {"module.py": digest(tmp_path / "module.py")}
    references = []
    for name, sources in (("old", old), ("current", current)):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "native.txt").write_bytes(b"retained native control evidence")
        path = folder / "review.json"
        write(path, {"artifacts": {"native.txt": digest(folder / "native.txt")}, "source_sha256": sources})
        references.append({"path": path.relative_to(tmp_path).as_posix(), "sha256": digest(path)})
    write(
        tmp_path / INDEX,
        {
            "schema_version": 2,
            "components": [{"id": "runtime", "review": references[1], "sources": ["module.py"]}],
            "historical_reviews": [{"review": references[0], "superseded_sources": ["module.py"]}],
        },
    )
    return tmp_path


def test_explicit_fresh_source_proof_preserves_historical_review_bytes(qualified_history: Path) -> None:
    before = (qualified_history / "old/review.json").read_bytes()
    assert validate(qualified_history)["ok"]
    assert (qualified_history / "old/review.json").read_bytes() == before


@pytest.mark.parametrize(
    "change, expected_error",
    [
        ("none", None),
        ("raw bytes", "Qualification bytes differ"),
        ("version type", "Expected a versioned qualification history"),
        ("review type", "Qualification history requires a list"),
        ("missing review scope", "Source supersessions differ"),
    ],
)
def test_separate_qualification_history_preserves_v2_bindings(
    qualified_history: Path, change: str, expected_error: str | None
) -> None:
    path = qualified_history / INDEX
    history_path = qualified_history / HISTORY
    before = validate(qualified_history)
    prior_bytes = (qualified_history / "old/review.json").read_bytes()
    index = json.loads(path.read_bytes())
    history = {"schema_version": 1, "historical_reviews": index.pop("historical_reviews")}
    if change == "version type":
        history["schema_version"] = True
    elif change == "review type":
        history["historical_reviews"] = {}
    elif change == "missing review scope":
        history["historical_reviews"][0]["superseded_sources"] = []
    write(history_path, history)
    write(path, {**index, "schema_version": 3, "history_sha256": digest(history_path)})
    if change == "raw bytes":
        history_path.write_bytes(history_path.read_bytes() + b"\n")
    result = validate(qualified_history)
    if expected_error is None:
        assert result == before and result["ok"]
    else:
        assert not result["ok"] and any(expected_error in message for message in result["errors"])
    assert (qualified_history / "old/review.json").read_bytes() == prior_bytes


def test_qualification_review_is_opened_once_for_hashing_and_parsing(
    qualified_history: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = qualified_history / INDEX
    index = json.loads(path.read_bytes())
    index["components"].append(
        {"id": "stable-component", "review": index["historical_reviews"][0]["review"], "sources": ["stable.py"]}
    )
    write(path, index)
    open_file = Path.open
    reads = dict.fromkeys(
        (qualified_history / name for name in ("current/review.json", "old/review.json", "old/native.txt")),
        0,
    )

    def observe_open(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path in reads:
            reads[path] += 1
        return open_file(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", observe_open)
    assert validate(qualified_history)["ok"]
    assert list(reads.values()) == [1, 1, 1]


def test_over_budget_qualification_is_rejected_without_reading_contents(
    qualified_history: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = qualified_history / INDEX
    with index.open("r+b") as stream:
        stream.truncate(DOCUMENT_BYTE_LIMIT + 1)
    open_file = Path.open

    def reject_read(*args: object, **kwargs: object) -> bytes:
        raise AssertionError("the oversized qualification contents were read")

    def observe_open(path: Path, *args: Any, **kwargs: Any) -> Any:
        stream: Any = open_file(path, *args, **kwargs)
        if path == index:
            stream.read = reject_read
        return stream

    monkeypatch.setattr(Path, "open", observe_open)
    result = validate(qualified_history)
    assert result["errors"] == ["Qualification document exceeds its byte budget"]


@pytest.mark.parametrize(
    "change",
    [
        "current-source",
        "old-evidence",
        "current-evidence",
        "review",
        "missing-supersession",
        "extra-supersession",
        "duplicate-review",
        "duplicate-source",
        "duplicate-current-review",
        "conflicting-current-review",
    ],
)
def test_unproven_changes_and_inconsistent_supersessions_fail(qualified_history: Path, change: str) -> None:
    index_path = qualified_history / INDEX
    index = json.loads(index_path.read_bytes())
    if change == "current-source":
        (qualified_history / "module.py").write_bytes(b"unqualified change")
    elif change in {"old-evidence", "current-evidence"}:
        (qualified_history / ("old" if change == "old-evidence" else "current") / "native.txt").write_bytes(
            b"changed evidence"
        )
    elif change == "review":
        (qualified_history / "old/review.json").write_bytes(b"{}")
    elif change == "missing-supersession":
        index["historical_reviews"][0]["superseded_sources"] = []
    elif change == "extra-supersession":
        index["historical_reviews"][0]["superseded_sources"].append("stable.py")
    elif change == "duplicate-review":
        index["historical_reviews"].append(index["historical_reviews"][0])
    elif change == "duplicate-current-review":
        index["components"].append(index["components"][0])
    elif change == "conflicting-current-review":
        path = qualified_history / "conflict/review.json"
        write(path, {"artifacts": {}, "source_sha256": {"module.py": "a" * 64}})
        index["components"].append(
            {
                "id": "conflict",
                "review": {"path": "conflict/review.json", "sha256": digest(path)},
                "sources": ["module.py"],
            }
        )
    else:
        index["historical_reviews"][0]["superseded_sources"].append("module.py")
    write(index_path, index)
    result = validate(qualified_history)
    assert not result["ok"] and result["errors"]


def test_components_can_reuse_unchanged_scopes_from_an_older_review(qualified_history: Path) -> None:
    path = qualified_history / INDEX
    index = json.loads(path.read_bytes())
    index["components"].append(
        {"id": "stable-component", "review": index["historical_reviews"][0]["review"], "sources": ["stable.py"]}
    )
    write(path, index)
    assert validate(qualified_history)["ok"]
    (qualified_history / "stable.py").write_bytes(b"changed live component")
    assert not validate(qualified_history)["ok"]


def test_shared_review_rejects_conflicting_digests(qualified_history: Path) -> None:
    path = qualified_history / INDEX
    index = json.loads(path.read_bytes())
    historical = index["historical_reviews"][0]["review"]
    index["components"].append({"id": "stable-component", "review": dict(historical), "sources": ["stable.py"]})
    historical["sha256"] = "0" * 64
    write(path, index)

    result = validate(qualified_history)
    assert not result["ok"]
    assert result["errors"] == [f"Conflicting qualification digests: {Path('old/review.json')}"]


def test_archived_sources_can_change_or_leave_the_checkout(qualified_history: Path) -> None:
    path = qualified_history / "stable.py"
    archived_review = (qualified_history / "old/review.json").read_bytes()

    path.write_bytes(b"new unrelated implementation")
    assert validate(qualified_history)["ok"]
    path.unlink()
    assert validate(qualified_history)["ok"]
    assert (qualified_history / "old/review.json").read_bytes() == archived_review


@pytest.mark.parametrize(("name", "value"), [("stable.py", "bad-digest"), ("../elsewhere.py", "a" * 64)])
def test_historical_source_inventory_requires_portable_ids_and_digests(
    qualified_history: Path, name: str, value: str
) -> None:
    index_file = qualified_history / INDEX
    index = json.loads(index_file.read_bytes())
    review_file = qualified_history / "old/review.json"
    review = json.loads(review_file.read_bytes())
    review["source_sha256"][name] = value
    write(review_file, review)
    index["historical_reviews"][0]["review"]["sha256"] = digest(review_file)
    write(index_file, index)

    assert not validate(qualified_history)["ok"]


def test_byte_bound_qualification_paths_have_explicit_git_transport() -> None:
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("Git checkout is required for qualification transport")

    index = json.loads((ROOT / INDEX).read_bytes())
    paths = {path for component in index["components"] for path in component["sources"]}
    historical = index.get("historical_reviews", [])
    paths.add(INDEX)
    if index["schema_version"] == 3:
        paths.add(HISTORY)
        historical = json.loads((ROOT / HISTORY).read_bytes())["historical_reviews"]
    references = {item["review"]["path"] for item in (*index["components"], *historical)}
    for reference in references:
        review_path = Path(reference)
        paths.add(reference)
        artifacts = json.loads((ROOT / review_path).read_bytes())["artifacts"]
        paths.update((review_path.parent / path).as_posix() for path in artifacts)

    environment = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    raw = subprocess.check_output(
        [git, "-c", "core.longpaths=true", "check-attr", "-z", "--stdin", "text", "eol"],
        cwd=ROOT,
        env=environment,
        input="\0".join(sorted(paths)).encode() + b"\0",
        timeout=20,
    )
    fields = raw.decode().split("\0")[:-1]
    attributes: dict[str, dict[str, str]] = {}
    for name, attribute, value in zip(fields[::3], fields[1::3], fields[2::3], strict=True):
        attributes.setdefault(name, {})[attribute] = value

    assert set(attributes) == paths
    unqualified = sorted(
        name for name, settings in attributes.items() if settings["text"] != "unset" and settings["eol"] != "lf"
    )
    assert not unqualified


@pytest.mark.parametrize("autocrlf", ["true", "false"])
def test_bun_qualification_bytes_survive_git_checkout(autocrlf: str) -> None:
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("Git checkout is required for the checkout filter control")

    environment = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    bundle = ROOT / "artifacts/repaired-skill-readiness/bun-runtime-v2"
    for name in ("review.json", "reproduce.py", "linux/result.json", "windows/result.json"):
        file = bundle / name
        path = file.relative_to(ROOT).as_posix()
        output = subprocess.run(
            [
                git,
                "-c",
                "core.longpaths=true",
                "-c",
                f"core.autocrlf={autocrlf}",
                "cat-file",
                "--filters",
                f"--path={path}",
                f":{path}",
            ],
            cwd=ROOT,
            env=environment,
            check=True,
            capture_output=True,
            timeout=20,
        )
        assert file.read_bytes() == output.stdout, path


@pytest.mark.parametrize(
    "case", ["valid", "changed", "duplicate", "ambiguous", "invalid", "empty", "wrong_hash", "traversal"]
)
def test_explicit_source_records_preserve_binding(qualified_history: Path, case: str) -> None:
    root = qualified_history
    path = root / "current/review.json"
    review = json.loads(path.read_bytes())
    original = review.pop("source_sha256")
    rows = [{"path": name, "sha256": value} for name, value in original.items()]
    if case == "changed":
        (root / "module.py").write_bytes(b"edited")
    elif case == "duplicate":
        rows *= 2
    elif case == "ambiguous":
        review["source_sha256"] = original
    elif case == "invalid":
        rows[0]["extra"] = "unexpected"
    elif case == "empty":
        rows.clear()
    elif case == "wrong_hash":
        rows[0]["sha256"] = "bad"
    elif case == "traversal":
        rows.append({"path": "../other", "sha256": "0" * 64})
    write(path, {**review, "source_records": rows})
    index = json.loads((root / INDEX).read_bytes())
    index["components"][0]["review"]["sha256"] = digest(path)
    write(root / INDEX, index)
    assert validate(root)["ok"] is (case == "valid")


@pytest.mark.parametrize("stale", [False, True])
def test_qualified_review_must_agree_with_other_current_sources(qualified_history: Path, stale: bool) -> None:
    root = qualified_history
    name = "data/improvement_ledger_reviews/example.json"
    module = "module.py"
    evidence = [
        {"path": module, "sha256": "0" * 64 if stale else digest(root / module)},
        {"path": "outside-native-scope.md", "sha256": "1" * 64},
    ]
    phases = {phase: {"evidence": evidence} for phase in ("revision", "research")}
    write(root / name, {"phases": phases})
    review = root / "current/review.json"
    value = json.loads(review.read_bytes())
    value["source_sha256"][name] = digest(root / name)
    write(review, value)
    index = json.loads((root / INDEX).read_bytes())
    component = index["components"][0]
    component["review"]["sha256"] = digest(review)
    component["sources"].insert(0, name)
    write(root / INDEX, index)
    result = validate(root)
    assert result["ok"] is not stale
    assert result["errors"] == (
        [f"Conflicting evidence for {module} in {name} ({phase})" for phase in ("revision", "research")]
        if stale
        else []
    )


@pytest.mark.parametrize("record", [{}, {"phases": {"research": None}}, {"phases": {"research": {"evidence": [None]}}}])
def test_ledger_cross_check_rejects_malformed_records(record: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="Expected"):
        ledger_conflicts("review.json", record, {})
