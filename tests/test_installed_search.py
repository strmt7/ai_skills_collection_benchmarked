"""Exercise installed lookup without Git, network or any actual package execution."""

from __future__ import annotations

import hashlib
import itertools
import json
import runpy
from pathlib import Path
from typing import Any

import _installed_search as lookup
import pytest


@pytest.fixture
def library(tmp_path: Path) -> dict[str, Any]:
    files = {}
    skills = []
    for name in ("alpha", "beta", "gamma", "delta"):
        folder = f"included/improved/skills/{name}"
        entry = f"library/skills/{name}/SKILL.md"
        source = f"{folder}/SKILL.md"
        skills.append(
            {
                "entrypoint": entry,
                "id": f"example-{name}",
                "maintained_entrypoint": source,
                "search_name": name,
                "search_description": "shared test example",
                "preview": "shared test example",
            }
        )
        for path, body in (
            (entry, "wrapper"),
            (source, "citationdecorator"),
            (f"{folder}/provenance/checkout/SKILL.md", f"hidden{name}"),
        ):
            target = tmp_path / path
            target.parent.mkdir(parents=True, exist_ok=True)
            data = body.encode()
            target.write_bytes(data)
            files[path] = {"sha256": hashlib.sha256(data).hexdigest()}
    return {"routing_version": 3, "variant": "maintained", "files": files, "skills": skills}


def save(root: Path, manifest: dict[str, Any]) -> None:
    (root / "package-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def install_record(root: Path, manifest: dict[str, Any], name: str, data: bytes) -> None:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    manifest["files"][name] = {"sha256": hashlib.sha256(data).hexdigest()}


def declare_actions(root: Path, manifest: dict[str, Any], name: str, rules: dict[str, Any]) -> Path:
    path = f"included/improved/skills/{name}/references/actions.json"
    install_record(root, manifest, path, json.dumps(rules).encode())
    return root / path


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"details": True, "explain": True, "offset": 1},
        {"require_scope": ("EXAMPLE", "test"), "explain": True, "can": ["read-code"]},
        {"focused": True, "distinct": True, "varied": True, "explain": True},
        {"distinct": True, "details": True, "can": ["read-code"]},
        {"recommend": True, "explain": True, "can": ["read-code"]},
    ],
)
def test_batch_matches_single_pages_and_reads_each_path_once(tmp_path, library, monkeypatch, options):
    declare_actions(tmp_path, library, "alpha", {"review": ["read-code"]})
    declare_actions(tmp_path, library, "beta", {"check": ["read-code"]})
    save(tmp_path, library)
    queries = ("alpha beta", "shared", "hiddenbeta", "unknown", "alpha", "gamma", "delta", "shared")
    expected = [lookup.search(tmp_path, text, exact=False, limit=1, **options) for text in queries]
    reads = set()
    original = lookup._read

    def observe(root, path, limit):
        assert path not in reads
        reads.add(path)
        return original(root, path, limit)

    with monkeypatch.context() as patch:
        patch.setattr(lookup, "_read", observe)
        result = lookup.search(tmp_path, queries[0], also=queries[1:], exact=False, limit=1, **options)
    assert "package-manifest.json" in reads and library["skills"][0]["maintained_entrypoint"] in reads
    assert result == {"pages": expected}
    (tmp_path / library["skills"][0]["maintained_entrypoint"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        lookup.search(tmp_path, queries[0], also=queries[1:], exact=False, limit=1, **options)


def test_batch_never_combines_topics_or_substitutes_an_available_runner_up(tmp_path, library):
    declare_actions(tmp_path, library, "alpha", {"$topics": [["rust", "client"]], "review": ["read-code"]})
    declare_actions(tmp_path, library, "beta", {"change": ["edit-code"]})
    save(tmp_path, library)
    queries = ("alpha Rust", "alpha client", "alpha Rust client", "beta beta alpha", "unknown", "alpha Rust client")
    pages = lookup.search(
        tmp_path, queries[0], also=queries[1:], exact=False, limit=1, can=["read-code"], recommend=True, explain=True
    )["pages"]
    assert [page["decision"] for page in pages] == [
        "no_topic",
        "no_topic",
        "candidate",
        "unavailable",
        "no_match",
        "candidate",
    ]
    assert [bool(page["matches"]) for page in pages] == [False, False, True, False, False, True]
    assert [i for i, page in enumerate(pages) if "unavailable_reason" in page] == [3]
    assert pages[2] == pages[5]
    pages[2]["matches"][0]["procedures"].clear()
    pages[2]["availability"].clear()
    assert pages[5]["matches"][0]["procedures"] == ["review"] and pages[5]["availability"]["eligible"] == 1


@pytest.mark.parametrize(
    ("mode", "extra", "reason"),
    [
        ("--id", ["alpha"], "--task"),
        ("--task", ["beta", " "], "4096"),
        ("--task", ["a" * 4097], "4096"),
        ("--task", ["beta"] * 8, "eight"),
    ],
)
def test_batch_rejects_all_invalid_requests_before_io(monkeypatch, capsys, mode, extra, reason):
    monkeypatch.setattr(lookup, "_read", lambda *_: pytest.fail("unexpected read"))
    assert lookup.main([mode, "alpha", *(arg for text in extra for arg in ("--also", text))]) == 2
    captured = capsys.readouterr()
    assert not captured.out and reason in json.loads(captured.err)["error"]


def test_batch_never_prints_partial_results_if_a_later_wrapper_changed(tmp_path, library, monkeypatch, capsys):
    save(tmp_path, library)
    monkeypatch.setattr(lookup, "__file__", str(tmp_path / "library/find/__main__.py"))
    (tmp_path / library["skills"][1]["entrypoint"]).write_bytes(b"changed")
    assert lookup.main(["--task", "alpha", "--also", "beta"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "digest mismatch" in json.loads(captured.err)["error"]


@pytest.mark.parametrize("text", ["alpha", "alpha pytorchlight", "alpha pytorch2"])
def test_topic_mismatch_abstains_without_hiding_an_available_guide(tmp_path, library, text):
    declare_actions(tmp_path, library, "alpha", {"$topics": ["pytorch"], "review": ["read-code"]})
    declare_actions(tmp_path, library, "beta", {"check": ["read-code"]})
    save(tmp_path, library)
    listing = first_result(tmp_path, text)
    assert listing["matches"][0]["procedures"] == ["review"]
    strict = first_result(tmp_path, text, recommend=True)
    assert strict["availability"] == listing["availability"]
    assert strict["decision"] == "no_topic" and strict["matches"] == [] and not strict["more"]


@pytest.mark.parametrize("text", ["alpha PyTorch", "alpha (ＴＯＲＣＨ)", "alpha torch.nn"])
def test_any_topic_matches_a_whole_normalized_word(tmp_path, library, text):
    declare_actions(tmp_path, library, "alpha", {"review": ["read-code"], "$topics": ["pytorch", "torch"]})
    save(tmp_path, library)
    strict = first_result(tmp_path, text, recommend=True)
    assert strict["decision"] == "candidate" and strict["matches"][0]["procedures"] == ["review"]


@pytest.mark.parametrize(
    ("text", "decision"),
    [
        ("client", "candidate"),
        ("ＡＣＭＥ reader in Rust", "candidate"),
        ("RUST acme-reader", "candidate"),
        ("reader acme", "no_topic"),
        ("reader in Rust", "no_topic"),
        ("Rust acme readers", "no_topic"),
        ("acme in Go", "no_topic"),
        ("reader", "no_topic"),
    ],
)
def test_topic_group_requires_every_word_without_changing_lists(tmp_path, library, text, decision):
    rules = {"review": ["read-code"], "$topics": ["client", ["acme", "reader", "rust"]]}
    declare_actions(tmp_path, library, "alpha", rules)
    declare_actions(tmp_path, library, "beta", {"review": ["read-code"]})
    save(tmp_path, library)
    query = "alpha alpha beta " + text
    assert first_result(tmp_path, query)["matches"][0]["id"] == "example-alpha"
    result = first_result(tmp_path, query, recommend=True)
    assert result["decision"] == decision
    assert [row["id"] for row in result["matches"]] == (["example-alpha"] if decision == "candidate" else [])


@pytest.mark.parametrize(
    ("language", "text", "decision"),
    [
        ("python", "Python Azure App Configuration", "candidate"),
        ("python", "Azure App Configuration", "no_topic"),
        ("python", "Python app configuration", "no_topic"),
        ("typescript", "TypeScript AppConfigurationClient", "candidate"),
        ("typescript", "AppConfigurationClient for Java", "no_topic"),
        ("typescript", "Azure App Configuration JSON", "no_topic"),
        ("typescript", "Azure App Configuration in Node.js", "candidate"),
    ],
)
def test_app_configuration_uses_the_declared_sdk_context(tmp_path, library, language, text, decision):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills"
    declaration = root / f"azure-appconfiguration-{language}/references/actions.json"
    rules = json.loads(declaration.read_bytes())
    declare_actions(tmp_path, library, "alpha", rules)
    save(tmp_path, library)
    result = lookup.search(
        tmp_path, "alpha " + text, exact=False, limit=1, can=["read-code", "read-tests"], recommend=True
    )
    assert result["decision"] == decision


def test_topic_does_not_grant_an_action_or_promote_an_alternative(tmp_path, library):
    declare_actions(tmp_path, library, "alpha", {"review": ["read-code"], "$topics": ["kotlin"]})
    declare_actions(tmp_path, library, "beta", {"review": ["read-code"]})
    save(tmp_path, library)
    text = "alpha alpha beta"
    assert first_result(tmp_path, text)["matches"][0]["id"] == "example-alpha"
    assert first_result(tmp_path, text, recommend=True)["decision"] == "no_topic"
    declare_actions(tmp_path, library, "alpha", {"review": ["read-tests"], "$topics": ["kotlin"]})
    save(tmp_path, library)
    assert first_result(tmp_path, text + " Kotlin", recommend=True)["decision"] == "unavailable"


@pytest.mark.parametrize(
    "topics",
    [
        None,
        [],
        "python",
        ["a b"],
        ["a"],
        ["Python"],
        [1],
        ["http", "http"],
        [[]],
        [["rust"]],
        [["rust", "rust"]],
        [["rust", "sdk"], ["sdk", "rust"]],
        [["rust", "SDK"]],
        [["rust", "client library"]],
        [["rust", ["client"]]],
        [["rust", 1]],
        [["sdk" + str(i) for i in range(9)]],
        ["a" * 65],
        ["sdk" + str(i) for i in range(17)],
    ],
)
def test_bad_topics_rejected_by_export_and_search(topics):
    from _overlay_inventory import check_actions

    data = json.dumps({"review": ["read-code"], "$topics": topics}).encode()
    for validate in (lookup.procedures, check_actions):
        with pytest.raises(ValueError):
            validate(data)


@pytest.mark.parametrize(
    ("name", "review", "write", "verify"),
    [
        ("azure-appconfiguration-python", "trace-setting", "test-setting", "verify-setting"),
        ("azure-appconfiguration-typescript", "trace-setting", "test-setting", "verify-setting"),
        ("python-ordered-work", "trace-transformation", "test-transformation", "verify-transformation"),
        ("python-config-precedence", "trace-setting", "test-precedence", "verify-setting"),
        ("pydantic-partial-updates", "trace-update", "test-merge", "verify-update"),
        ("fastapi-router-contracts", "trace-route", "test-endpoint", "verify-endpoint"),
    ],
)
def test_procedure_requirements_do_not_equate_authoring_with_execution(name, review, write, verify):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills" / name
    raw = (root / "references/actions.json").read_bytes()
    assert json.loads(raw)["$topics"]
    checks = lookup.procedures(raw)
    inspect = {"read-code", "read-tests"}
    expected = {
        review: inspect,
        write: inspect | {"write-tests"},
        verify: inspect | {"run-tests"},
    }
    if name == "python-ordered-work":
        expected["reason-from-spec"] = {"read-prompt"}
    assert {label: set(needs) for label, needs in checks.items()} == expected
    text = (root / "SKILL.md").read_text(encoding="utf-8")
    assert all(f"`{label}`" in text for label in checks)


@pytest.mark.parametrize(
    ("name", "actions"),
    [
        (
            "paired-api-regression",
            {
                "trace-dispatch": set(),
                "test-dispatch": {"write-tests"},
                "verify-dispatch": {"run-tests"},
                "challenge-dispatch": {"run-tests", "run-mutations"},
            },
        ),
        (
            "coding-standards-current",
            {
                "trace-contract": set(),
                "change-contract": {"edit-code"},
                "test-contract": {"write-tests"},
                "verify-contract": {"run-tests"},
            },
        ),
    ],
)
def test_boundary_reviews_check_permissions_independently(tmp_path, library, name, actions):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills" / name
    rules = json.loads((root / "references/actions.json").read_bytes())
    guide = (root / "SKILL.md").read_text(encoding="utf-8")
    assert all(f"`{label}`" in guide for label in actions)
    declare_actions(tmp_path, library, "alpha", rules)
    entries = lookup.entries(library)
    for count in range(len(lookup.ACTIONS) + 1):
        for offered in itertools.combinations(sorted(lookup.ACTIONS), count):
            available = set(offered)
            allowed, _ = lookup.eligible(tmp_path, library, entries, available)
            expected = sorted(
                label for label, required in actions.items() if {"read-code", "read-tests"} | required <= available
            )
            assert allowed == ({"example-alpha": expected} if expected else {})


@pytest.mark.parametrize(
    ("name", "context", "decision"),
    [
        ("coding-standards-current", "TypeScript", "candidate"),
        ("coding-standards-current", "JavaScript", "candidate"),
        ("coding-standards-current", "Zod", "candidate"),
        ("coding-standards-current", "Java", "no_topic"),
        ("coding-standards-current", "TypeScriptish", "no_topic"),
        ("paired-api-regression", "two implementations", "candidate"),
        ("paired-api-regression", "feature flag", "candidate"),
        ("paired-api-regression", "multiple backends", "candidate"),
        ("paired-api-regression", "API parity", "candidate"),
        ("paired-api-regression", "feature announcement", "no_topic"),
        ("paired-api-regression", "single backend", "no_topic"),
        ("paired-api-regression", "route map", "no_topic"),
    ],
)
def test_boundary_recommendations_require_a_relevant_context(tmp_path, library, name, context, decision):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills" / name
    rules = json.loads((root / "references/actions.json").read_bytes())
    declare_actions(tmp_path, library, "alpha", rules)
    save(tmp_path, library)
    result = lookup.search(
        tmp_path, f"alpha {context}", exact=False, limit=1, can=["read-code", "read-tests"], recommend=True
    )
    assert result["decision"] == decision


@pytest.mark.parametrize(
    ("name", "procedure", "subject", "unrelated"),
    [
        ("clarify-when-needed", "identify-decision", "underspecified change", "ambiguous import"),
        ("api-design-current", "compare-contracts", "HTTP API", "HTTP client installation"),
        ("backend-patterns-current", "review-delivery", "queue worker", "CSS background color"),
        ("backend-patterns-current", "review-delivery", "outbox", "email reply"),
        ("backend-patterns-current", "review-delivery", "job delivery", "job application"),
        ("backend-patterns-current", "review-delivery", "idempotency key", "keyboard shortcuts"),
        ("nextjs-turbopack-cache", "review-build", "Turbopack", "Webpack"),
        ("nextjs-turbopack-cache", "review-build", "Next.js build cache", "Next.js route cache"),
    ],
)
def test_text_review_has_independent_access_and_topic_checks(tmp_path, library, name, procedure, subject, unrelated):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills" / name
    rules = json.loads((root / "references/actions.json").read_bytes())
    declare_actions(tmp_path, library, "alpha", rules)
    save(tmp_path, library)
    rows = lookup.entries(library)
    allowed, _ = lookup.eligible(tmp_path, library, rows, {"read-prompt"})
    assert allowed["example-alpha"] == [procedure]
    other, _ = lookup.eligible(tmp_path, library, rows, set(lookup.ACTIONS) - {"read-prompt"})
    assert procedure not in other.get("example-alpha", [])
    result = lookup.search(
        tmp_path,
        f"alpha {subject}",
        exact=False,
        limit=1,
        can=["read-prompt"],
        recommend=True,
        also=(f"alpha {unrelated}",),
    )
    accepted, outside = result["pages"]
    assert accepted["matches"][0]["procedures"] == [procedure]
    assert outside["decision"] == "no_topic" and not outside["matches"]


def test_job_procedures_require_only_the_actions_for_the_selected_step():
    root = Path(__file__).resolve().parents[1] / "included/improved/skills/backend-patterns-current"
    actions = lookup.procedures((root / "references/actions.json").read_bytes())
    inspect = {"read-code", "read-tests"}
    assert {label: set(required) for label, required in actions.items()} == {
        "review-delivery": {"read-prompt"},
        "trace-job": inspect,
        "change-worker": inspect | {"edit-code"},
        "test-redelivery": inspect | {"write-tests"},
        "verify-redelivery": inspect | {"run-tests"},
    }


def test_explicit_support_review_remains_manual_with_all_actions(tmp_path, library):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills/support-reply-review"
    original = (root / "provenance/original-SKILL.md").read_bytes()
    assert b"disable-model-invocation: true" in original
    install_record(tmp_path, library, library["skills"][0]["entrypoint"], original.replace(b"\r\n", b"\n"))
    rules = (root / "references/actions.json").read_bytes()
    assert lookup.procedures(rules) == {"review-draft": ["read-prompt"]}
    declare_actions(tmp_path, library, "alpha", json.loads(rules))
    save(tmp_path, library)
    for flags in (["read-prompt"], sorted(lookup.ACTIONS)):
        result = lookup.search(tmp_path, "alpha", exact=False, limit=1, can=flags, explain=True, recommend=True)
        assert result["unavailable_reason"] == "manual_only"
        assert not result["matches"]


def test_api_review_does_not_infer_execution_or_project_access(tmp_path, library):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills/api-design-current"
    declare_actions(tmp_path, library, "alpha", json.loads((root / "references/actions.json").read_bytes()))
    rows = lookup.entries(library)
    for prompt, code, tests, execute in itertools.product((False, True), repeat=4):
        capabilities = {"read-prompt": prompt, "read-code": code, "read-tests": tests, "run-tests": execute}
        allowed, _ = lookup.eligible(tmp_path, library, rows, {key for key, enabled in capabilities.items() if enabled})
        expected = ["compare-contracts"] if prompt else []
        if code and tests:
            expected.append("trace-consumers")
            if execute:
                expected.append("verify-compatibility")
        assert allowed.get("example-alpha", []) == expected


def test_scope_filter_preserves_order_explanation_and_page_boundaries(tmp_path, library):
    for row in library["skills"]:
        if row["search_name"] in {"beta", "delta"}:
            row["search_description"] += " C++ parser"
    save(tmp_path, library)

    def browse(**kwargs):
        return lookup.search(tmp_path, "shared alpha", exact=False, details=True, explain=True, **kwargs)

    expected = [r for r in browse(limit=5)["matches"] if r["id"] in {"example-beta", "example-delta"}]
    assert len(expected) == 2
    for offset in range(3):
        page = browse(limit=1, offset=offset, require_scope=("Ｃ＋＋", "Parser", "c++"))
        assert page == {"more": offset == 0, "matches": expected[offset : offset + 1]}
    assert browse(limit=5, require_scope=("C",))["matches"] == []
    assert browse(limit=5, require_scope=("c++", "beta"))["matches"] == [
        r for r in expected if r["id"] == "example-beta"
    ]
    assert not lookup.search(tmp_path, "unrelated", exact=False, limit=1, require_scope=("alpha",))["matches"]


def test_scope_filter_ignores_body_and_checks_integrity_before_filtering(tmp_path, library):
    save(tmp_path, library)
    query = "hiddenalpha shared"
    assert not lookup.search(tmp_path, query, exact=False, limit=3, require_scope=("hiddenalpha",))["matches"]
    (tmp_path / library["skills"][0]["maintained_entrypoint"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        lookup.search(tmp_path, query, exact=False, limit=3, require_scope=("beta",))


def test_scope_filter_precedes_duplicate_grouping_and_respects_permissions(tmp_path, library):
    for name in ("beta", "alpha"):
        declare_actions(tmp_path, library, name, {"review": ["read-code"]})
        install_record(tmp_path, library, f"included/improved/skills/{name}/provenance/checkout/SKILL.md", b"same")
    save(tmp_path, library)
    page = lookup.search(
        tmp_path,
        "alpha shared",
        exact=False,
        limit=5,
        require_scope=("beta",),
        can=["read-code"],
        distinct=True,
        details=True,
    )
    (match,) = page["matches"]
    assert match["id"] == "example-beta"
    assert match["same_instruction_ids"] == []
    assert match["procedures"] == ["review"]
    assert page["availability"]["eligible"] == 2
    assert "decision" not in page
    assert not lookup.search(tmp_path, "shared", exact=False, limit=1, require_scope=("gamma",), can=["read-code"])[
        "matches"
    ]


@pytest.mark.parametrize("required", [("",), ("a",), ("foo-bar",), ("C++ library",), ("x" * 65,), ("word",) * 9])
def test_invalid_scope_terms_fail_before_reading(required):
    with pytest.raises(ValueError, match="--require-scope"):
        lookup.search(Path(), "task", exact=False, limit=1, require_scope=required)


@pytest.mark.parametrize("args", [["--id", "example-alpha"], ["--task", "alpha", "--can", "read-code", "--recommend"]])
def test_scope_filter_cannot_change_exact_or_automatic_selection(args, capsys):
    assert lookup.main([*args, "--require-scope", "beta"]) == 2
    assert "--require-scope" in json.loads(capsys.readouterr().err)["error"]


def test_requirements_show_one_guide_without_ranking_or_reading_other_files(tmp_path, library, monkeypatch, capsys):
    declare_actions(
        tmp_path,
        library,
        "alpha",
        {
            "$topics": [["config", "python"], "argparse"],
            "inspect": ["read-code"],
            "change": ["read-tests", "read-code", "edit-code"],
        },
    )
    declare_actions(tmp_path, library, "beta", {}).unlink()
    save(tmp_path, library)
    monkeypatch.setattr(lookup, "__file__", str(tmp_path / "library/find/__main__.py"))
    paths = []
    read = lookup._read

    def track(root, name, budget):
        paths.append(name)
        return read(root, name, budget)

    monkeypatch.setattr(lookup, "_read", track)
    assert lookup.main(["--id", "example-alpha", "--requirements", "--can", "read-code", "--details"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert paths == [
        "package-manifest.json",
        "library/skills/alpha/SKILL.md",
        "included/improved/skills/alpha/references/actions.json",
    ]
    (match,) = data["matches"]
    assert match["id"] == "example-alpha" and "procedures" not in match
    assert "decision" not in data and "availability" not in data and not data["more"]
    assert match["requirements"] == {
        "manual_only": False,
        "topics": [["argparse"], ["config", "python"]],
        "required_actions": {"inspect": ["read-code"], "change": ["read-tests", "read-code", "edit-code"]},
        "missing_actions": {"inspect": [], "change": ["read-tests", "edit-code"]},
    }


@pytest.mark.parametrize("declared", [False, True])
def test_requirements_never_convert_manual_selection_into_a_recommendation(tmp_path, library, declared):
    path = library["skills"][0]["entrypoint"]
    install_record(tmp_path, library, path, b"---\ndisable-model-invocation: true\n---\n")
    rules = {"inspect": ["read-prompt"]} if declared else {}
    if declared:
        declare_actions(tmp_path, library, "alpha", rules)
    save(tmp_path, library)
    result = lookup.search(tmp_path, "example-alpha", exact=True, limit=1, requirements=True)
    (match,) = result["matches"]
    assert match["requirements"] == {"manual_only": True, "topics": [], "required_actions": rules}
    assert "procedures" not in match
    result = lookup.search(tmp_path, "example-alpha", exact=True, limit=1, requirements=True, can=["read-prompt"])
    assert result["matches"][0]["requirements"]["manual_only"]
    page = lookup.search(tmp_path, "alpha", exact=False, limit=1, recommend=True, can=["read-prompt"])
    assert page["decision"] == "unavailable" and not page["matches"]


def test_requirements_validate_only_requested_declaration_and_wrapper(tmp_path, library):
    path = declare_actions(tmp_path, library, "alpha", {"inspect": ["unknown"]})
    save(tmp_path, library)

    def inspect(key="example-alpha"):
        return lookup.search(tmp_path, key, exact=True, limit=1, requirements=True)

    assert inspect("alpha") == {"matches": [], "more": False}
    assert inspect("example-beta")["matches"][0]["requirements"]["required_actions"] == {}
    with pytest.raises(ValueError, match="required actions"):
        inspect()
    path.write_bytes(b'{"inspect":["read-code"]}')
    with pytest.raises(ValueError, match="digest mismatch"):
        inspect()
    (tmp_path / library["skills"][1]["entrypoint"]).write_bytes(b"modified")
    with pytest.raises(ValueError, match="digest mismatch"):
        inspect("example-beta")
    library["variant"] = "original"
    save(tmp_path, library)
    with pytest.raises(ValueError, match="maintained"):
        inspect("absent")


def test_requirements_reject_invalid_combinations_before_io():
    with pytest.raises(ValueError, match="--id"):
        lookup.search(Path(), "alpha", exact=False, limit=1, requirements=True)
    for actions in ([], ["unknown-action"]):
        with pytest.raises(ValueError, match="--can"):
            lookup.search(Path(), "alpha", exact=True, limit=1, requirements=True, can=actions)


def test_supplied_contract_is_independent_of_repository_actions(tmp_path, library):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills/python-ordered-work"
    declaration = json.loads((root / "references/actions.json").read_bytes())
    declare_actions(tmp_path, library, "alpha", declaration)
    save(tmp_path, library)
    rows = lookup.entries(library)
    flags = ["read-prompt", "read-code", "read-tests", "write-tests", "run-tests"]
    for enabled in itertools.product((False, True), repeat=len(flags)):
        prompt, code, tests, write, run = enabled
        available = {name for name, active in zip(flags, enabled, strict=True) if active}
        allowed, _ = lookup.eligible(tmp_path, library, rows, available)
        expected = ["reason-from-spec"] if prompt else []
        if code and tests:
            expected.append("trace-transformation")
            if write:
                expected.append("test-transformation")
            if run:
                expected.append("verify-transformation")
        assert allowed.get("example-alpha", []) == sorted(expected)

    result = lookup.search(
        tmp_path,
        "alpha Python sequence",
        exact=False,
        limit=1,
        can=["read-prompt"],
        recommend=True,
        also=("alpha JavaScript sequence",),
    )
    accepted, other = result["pages"]
    assert accepted["matches"][0]["procedures"] == ["reason-from-spec"]
    assert other["decision"] == "no_topic" and other["matches"] == []


@pytest.mark.parametrize(
    ("name", "procedure", "required"),
    [
        ("search-first-current", "trace-callers", {"read-code", "search-code"}),
        ("pytest-required-cases", "verify-cases", {"read-code", "read-tests", "run-pytest"}),
        ("pytest-split-coverage", "compare-selections", {"read-tests", "run-pytest"}),
        ("property-testing-current", "design-properties", {"read-code", "read-tests", "write-tests"}),
        ("property-testing-current", "replay-counterexample", {"read-code", "read-tests", "run-tests"}),
        ("mutation-testing-current", "assess-mutants", {"read-code", "read-tests", "run-tests", "run-mutations"}),
    ],
)
def test_procedure_requires_each_capability(tmp_path, library, name, procedure, required):
    """Unrelated capabilities cannot stand in for one missing prerequisite."""
    root = Path(__file__).resolve().parents[1] / "included/improved/skills" / name
    declare_actions(tmp_path, library, "alpha", json.loads((root / "references/actions.json").read_bytes()))
    rows = lookup.entries(library)
    allowed, _ = lookup.eligible(tmp_path, library, rows, required)
    assert procedure in allowed["example-alpha"]
    for missing in required:
        allowed, _ = lookup.eligible(tmp_path, library, rows, set(lookup.ACTIONS) - {missing})
        assert procedure not in allowed.get("example-alpha", [])


def test_existing_failure_repair_does_not_require_test_writes(tmp_path, library):
    """Check all independent combinations of the five relevant permissions."""
    actions = ("read-code", "read-tests", "edit-code", "run-tests", "write-tests")
    path = "included/improved/skills/tdd-workflow-current/references/actions.json"
    rules = lookup.procedures((Path(__file__).resolve().parents[1] / path).read_bytes())
    declare_actions(tmp_path, library, "alpha", rules)
    rows = lookup.entries(library)
    for flags in itertools.product((False, True), repeat=len(actions)):
        code, tests, edit, run, write = flags
        expected = []
        if code and tests:
            if write:
                expected.append("write-regression-tests")
            if edit and run:
                expected.append("repair-existing-failure")
                if write:
                    expected.append("red-green-refactor")
        available = {name for name, enabled in zip(actions, flags, strict=True) if enabled}
        actual, _ = lookup.eligible(tmp_path, library, rows, available)
        assert actual.get("example-alpha", []) == sorted(expected), available


def test_actions_apply_before_ranking_grouping_and_paging(tmp_path, library):
    for name in ("alpha", "beta", "delta"):
        rules = {"check": ["read-code", "run-tests"], f"review-{name}": ["read-code"]}
        declare_actions(tmp_path, library, name, rules)
    library["skills"][3]["search_description"] = "excluded"
    save(tmp_path, library)
    assert len(lookup.search(tmp_path, "shared", exact=False, limit=5)["matches"]) == 3

    def page(offset: int, *actions: str) -> dict[str, Any]:
        return lookup.search(
            tmp_path,
            "shared",
            exact=False,
            limit=1,
            can=actions,
            distinct=True,
            varied=True,
            focused=True,
            details=True,
            explain=True,
            offset=offset,
        )

    first = page(0, "read-code")
    second = page(1, "read-code")
    assert first["availability"] == {"eligible": 3, "missing_actions": 0, "manual_only": 0, "undeclared": 1}
    assert first["more"] and not second["more"]
    for result, name in [(first, "alpha"), (second, "beta")]:
        (row,) = result["matches"]
        assert row["id"] == "example-" + name
        assert row["procedures"] == ["review-" + name] and not row["same_instruction_ids"]
    assert page(0, "read-code", "run-tests")["matches"][0]["procedures"] == ["check", "review-alpha"]
    empty = page(0, "run-tests")
    assert not empty["matches"] and not empty["more"] and empty["availability"]["missing_actions"] == 3


def test_action_filter_excludes_manual_and_undeclared_guides_before_diversification(tmp_path, library):
    for name in ("alpha", "beta"):
        declare_actions(tmp_path, library, name, {"review": ["read-code"]})
    install_record(tmp_path, library, library["skills"][0]["entrypoint"], b"---\ndisable-model-invocation: true\n---\n")
    save(tmp_path, library)
    result = lookup.search(tmp_path, "shared", can=["read-code"], exact=False, limit=2, varied=True)
    assert result["availability"] == {"eligible": 1, "missing_actions": 0, "manual_only": 1, "undeclared": 2}
    assert result["matches"] == [
        {"entrypoint": library["skills"][1]["entrypoint"], "preview": "shared test example", "procedures": ["review"]}
    ]
    assert lookup.search(tmp_path, "example-alpha", exact=True, limit=1)["matches"]
    with pytest.raises(ValueError, match="--can"):
        lookup.search(tmp_path, "example-alpha", exact=True, limit=1, can=["read-code"])


def first_result(root: Path, query: str, *, restrict: bool = True, recommend: bool = False) -> dict[str, Any]:
    return lookup.search(
        root,
        query,
        exact=False,
        limit=1,
        explain=True,
        details=True,
        can=["read-code"] if restrict else None,
        recommend=recommend,
    )


def test_explain_attributes_the_winner_without_exposing_excluded_guides(tmp_path, library):
    declare_actions(tmp_path, library, "alpha", {"read": ["read-code"]})
    declare_actions(tmp_path, library, "beta", {"test": ["read-code", "run-tests"], "edit": ["edit-code"]})
    declare_actions(tmp_path, library, "gamma", {"edit": ["edit-code"]})
    install_record(tmp_path, library, library["skills"][2]["entrypoint"], b"---\ndisable-model-invocation: true\n---\n")
    save(tmp_path, library)
    queries = ("gamma", "alpha", "delta", "beta", "hiddenalpha", "unmatched", "gamma")
    pages = lookup.search(
        tmp_path, queries[0], also=queries[1:], exact=False, limit=1, can=["read-code"], recommend=True, explain=True
    )["pages"]
    reasons = ("manual_only", None, "undeclared", "missing_actions", None, None, "manual_only")
    for page, reason in zip(pages, reasons, strict=True):
        assert page["availability"] == {"eligible": 1, "undeclared": 1, "manual_only": 1, "missing_actions": 1}
        if reason is None:
            assert "unavailable_reason" not in page
        else:
            assert page == {
                "availability": pages[0]["availability"],
                "decision": "unavailable",
                "unavailable_reason": reason,
                "matches": [],
                "more": False,
            }


def test_recommendation_returns_only_the_available_winner(tmp_path, library):
    for name in ("alpha", "beta"):
        declare_actions(tmp_path, library, name, {"review": ["read-code"], "check": ["run-tests"]})
    save(tmp_path, library)
    ordinary = first_result(tmp_path, "shared beta")
    assert ordinary["more"] and "decision" not in ordinary
    result = first_result(tmp_path, "shared beta", recommend=True)
    assert result == {**ordinary, "more": False, "decision": "candidate"}
    (winner,) = result["matches"]
    assert winner["id"] == "example-beta" and winner["procedures"] == ["review"]
    assert winner["overlap"]["scope"] == 2


@pytest.mark.parametrize("reason", ["manual_only", "missing_actions", "undeclared"])
def test_recommendation_does_not_promote_a_weaker_match(tmp_path, library, reason):
    declare_actions(tmp_path, library, "alpha", {"read": ["read-code"]})
    if reason == "manual_only":
        declare_actions(tmp_path, library, "beta", {"read": ["read-code"]})
        install_record(
            tmp_path, library, library["skills"][1]["entrypoint"], b"---\ndisable-model-invocation: true\n---\n"
        )
    elif reason == "missing_actions":
        declare_actions(tmp_path, library, "beta", {"test": ["run-tests"]})
    save(tmp_path, library)
    query = "beta shared"
    assert first_result(tmp_path, query, restrict=False)["matches"][0]["id"] == "example-beta"
    ordinary = first_result(tmp_path, query)
    assert ordinary["matches"][0]["id"] == "example-alpha"
    result = first_result(tmp_path, query, recommend=True)
    plain = lookup.search(tmp_path, query, exact=False, limit=1, can=["read-code"], recommend=True)
    assert plain == {"availability": ordinary["availability"], "decision": "unavailable", "matches": [], "more": False}
    assert result == {**plain, "unavailable_reason": reason}
    assert result["availability"][reason]
    (tmp_path / library["skills"][1]["maintained_entrypoint"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        first_result(tmp_path, query, recommend=True)


@pytest.mark.parametrize(("text", "reason"), [("hiddenbeta", "no_scope"), ("unrelated", "no_match")])
def test_recommendation_requires_scope_overlap(tmp_path, library, text, reason):
    for name in ("alpha", "beta", "gamma", "delta"):
        declare_actions(tmp_path, library, name, {"review": ["read-code"]})
    save(tmp_path, library)
    result = lookup.search(tmp_path, text, exact=False, limit=1, can=["read-code"], recommend=True)
    assert result["decision"] == reason and not result["matches"] and not result["more"]


@pytest.mark.parametrize("flags", ["--varied", "--distinct", "--focused", "--limit 2", "--offset 0", "--limit 0"])
def test_recommendation_rejects_list_options_before_io(capsys, flags):
    assert lookup.main(["--recommend", "--can", "read-code", "--task", "lookup", *flags.split()]) == 2
    assert "--recommend" in json.loads(capsys.readouterr().err)["error"]


def test_recommendation_requires_a_task_and_explicit_actions(capsys):
    for args in (["--task", "lookup"], ["--id", "example-alpha", "--can", "read-code"]):
        assert lookup.main(["--recommend", *args]) == 2
        assert "--recommend" in json.loads(capsys.readouterr().err)["error"]


def test_action_filter_has_no_implicit_fallback_or_probe(tmp_path, library, monkeypatch, capsys):
    save(tmp_path, library)
    monkeypatch.setattr(lookup, "__file__", str(tmp_path / "library/find/__main__.py"))
    assert lookup.main(["--can", "search-code", "--task", "shared"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert not data["matches"] and data["availability"]["undeclared"] == 4
    library["variant"] = "original"
    save(tmp_path, library)
    assert lookup.main(["--task", "shared", "--can", "read-code"]) == 2
    assert "maintained" in json.loads(capsys.readouterr().err)["error"]


@pytest.mark.parametrize("target", ["rules", "wrapper", "instructions"])
def test_action_filter_checks_all_relevant_bytes(tmp_path, library, target):
    path = declare_actions(tmp_path, library, "alpha", {"read": ["read-code"]})
    save(tmp_path, library)
    row = library["skills"][0]
    paths = {
        "rules": path,
        "wrapper": tmp_path / row["entrypoint"],
        "instructions": tmp_path / row["maintained_entrypoint"],
    }
    paths[target].write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        lookup.search(tmp_path, "shared", exact=False, limit=1, can=["read-code"])


@pytest.mark.parametrize(
    "data",
    [
        b"[]",
        b"{}",
        b'{"a":[]}',
        b'{"a":"read-code"}',
        b'{"a":["unknown"]}',
        b'{"a":[{}]}',
        b'{"a":["read-code","read-code"]}',
        b'{"a":["run-tests"],"a":["read-code"]}',
        b'{"bad name":["read-code"]}',
        json.dumps({str(i): ["read-code"] for i in range(9)}).encode(),
    ],
)
def test_invalid_procedure_rejected(data):
    with pytest.raises(ValueError):
        lookup.procedures(data)


def test_rank_original_words_but_never_return_body_or_rewritten_url(tmp_path, library):
    save(tmp_path, library)
    assert lookup.search(tmp_path, "hiddenbeta", exact=False, limit=1) == {
        "matches": [{"entrypoint": "library/skills/beta/SKILL.md", "preview": "shared test example"}],
        "more": False,
    }
    assert lookup.search(tmp_path, "citationdecorator", exact=False, limit=5) == {"matches": [], "more": False}
    for path in (tmp_path / "included/improved/skills/beta").rglob("SKILL.md"):
        before = path.read_bytes()
        path.write_bytes(b"changed")
        with pytest.raises(ValueError, match="digest mismatch"):
            lookup.search(tmp_path, "hiddenbeta", exact=False, limit=1)
        path.write_bytes(before)


def test_ties_match_id_order_and_more_means_an_actual_remaining_hit(tmp_path, library):
    save(tmp_path, library)
    first = lookup.search(tmp_path, "shared", exact=False, limit=2)
    assert first["more"] and len(first["matches"]) == 2
    library["skills"].reverse()
    save(tmp_path, library)
    all_rows = lookup.search(tmp_path, "shared", exact=False, limit=4)
    assert not all_rows["more"] and all_rows["matches"][:2] == first["matches"]
    assert [Path(item["entrypoint"]).parent.name for item in all_rows["matches"]] == ["alpha", "beta", "delta", "gamma"]


@pytest.mark.parametrize("focused", [False, True])
@pytest.mark.parametrize("explain", [False, True])
def test_task_pages_preserve_order_and_explanations(tmp_path, library, focused, explain):
    save(tmp_path, library)
    options = dict(exact=False, focused=focused, explain=explain, details=True)
    full = lookup.search(tmp_path, "shared", limit=5, **options)["matches"]
    assert len(full) == 4
    library["skills"].reverse()
    save(tmp_path, library)
    for offset in (0, 1, 2, 3, 4, 10**30):
        assert lookup.search(tmp_path, "shared", limit=2, offset=offset, **options) == {
            "matches": full[offset : offset + 2],
            "more": offset < 2,
        }


def test_offset_counts_only_eligible_matches_and_checks_skipped_sources(tmp_path, library):
    library["skills"][1]["search_description"] = "different"
    save(tmp_path, library)
    page = lookup.search(tmp_path, "shared", exact=False, limit=2, offset=1, focused=True)
    assert [Path(row["entrypoint"]).parent.name for row in page["matches"]] == ["delta", "gamma"]
    assert not page["more"]
    (tmp_path / library["skills"][0]["maintained_entrypoint"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        lookup.search(tmp_path, "shared", exact=False, limit=2, offset=4)


@pytest.mark.parametrize("mode, offset", [("--id", "0"), ("--id", "2"), ("--task", "-1")])
def test_invalid_offset_fails_before_reading_the_library(mode, offset, capsys):
    assert lookup.main([mode, "example-alpha", "--offset", offset]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "--offset" in json.loads(captured.err)["error"]


def test_varied_ranks_once_before_paging_and_preserves_every_match(tmp_path, library):
    for row, name in zip(library["skills"], ("format", "format", "chart", "chart"), strict=True):
        row["search_name"] = name
    save(tmp_path, library)
    query = "format chart"
    control = lookup.search(tmp_path, query, exact=False, limit=4, details=True, explain=True)
    first = lookup.search(tmp_path, query, exact=False, limit=2, details=True, explain=True, varied=True)
    rest = lookup.search(tmp_path, query, exact=False, limit=2, offset=2, details=True, explain=True, varied=True)
    assert first["more"] and not rest["more"]
    alpha, beta, delta, gamma = control["matches"]
    assert [row["id"] for row in control["matches"]] == [
        "example-alpha",
        "example-beta",
        "example-delta",
        "example-gamma",
    ]
    assert first["matches"] + rest["matches"] == [alpha, delta, beta, gamma]


def test_distinct_uses_verified_original_bytes_even_for_rebased_installations(tmp_path, library, monkeypatch):
    save(tmp_path, library)

    # All four rewritten guides match, but their original checkout instructions differ.
    def grouped(**options):
        return lookup.search(tmp_path, "shared", exact=False, distinct=True, **options)

    assert len(grouped(limit=5)["matches"]) == 4
    first = "included/improved/skills/alpha/provenance/checkout/SKILL.md"
    for name in ("beta", "delta"):
        path = first.replace("alpha", name)
        data = (tmp_path / first).read_bytes() + (b"\n" if name == "delta" else b"")
        (tmp_path / path).write_bytes(data)
        library["files"][path]["sha256"] = hashlib.sha256(data).hexdigest()
    save(tmp_path, library)
    reads = []
    read = lookup._read

    def track(root, name, budget):
        reads.append(name)
        return read(root, name, budget)

    monkeypatch.setattr(lookup, "_read", track)
    page = grouped(limit=1, explain=True, varied=True, focused=True)
    assert page["more"] and page["matches"][0]["other_matches"] == 1
    assert "same_instruction_ids" not in page["matches"][0]
    assert len(reads) == len(set(reads)) == 10  # manifest, four pairs of inputs and one wrapper
    detailed = grouped(limit=3, details=True, explain=True, varied=True, focused=True)
    assert not detailed["more"]
    assert [match["id"] for match in detailed["matches"]] == ["example-alpha", "example-delta", "example-gamma"]
    assert detailed["matches"][0]["same_instruction_ids"] == ["example-beta"]
    assert detailed["matches"][0]["overlap"] == page["matches"][0]["overlap"]
    assert (
        grouped(limit=2, offset=1, details=True, explain=True, varied=True, focused=True)["matches"]
        == detailed["matches"][1:]
    )
    (tmp_path / first.replace("alpha", "beta")).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        grouped(limit=1)


@pytest.mark.parametrize("flag", ["--varied", "--distinct"])
def test_grouping_and_diversification_require_a_task_before_reading_any_file(flag, capsys):
    assert lookup.main(["--id", "example", flag]) == 2
    assert json.loads(capsys.readouterr().err)["error"] == f"{flag} requires --task"


def test_exact_id_never_guesses_or_loads_other_bodies(tmp_path, library):
    save(tmp_path, library)
    (tmp_path / library["skills"][0]["maintained_entrypoint"]).unlink()
    assert lookup.search(tmp_path, "beta", exact=True, limit=1)["matches"] == []
    result = lookup.search(tmp_path, "example-beta", exact=True, limit=1)
    assert result["matches"][0]["entrypoint"] == library["skills"][1]["entrypoint"]
    (tmp_path / library["skills"][1]["entrypoint"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        lookup.search(tmp_path, "example-beta", exact=True, limit=1)


@pytest.mark.parametrize("exact", [True, False])
def test_details_show_complete_scope_without_loading_instructions_into_results(tmp_path, library, exact):
    row = library["skills"][1]
    row["search_description"] = "Long scope. " * 20 + "Only for λ."
    row["preview"] = row["search_description"][:143] + "…"
    save(tmp_path, library)
    if exact:
        (tmp_path / row["maintained_entrypoint"]).unlink()
    query = row["id"] if exact else "hiddenbeta"
    result = lookup.search(tmp_path, query, exact=exact, limit=1, details=True)
    assert result == {
        "matches": [{"entrypoint": row["entrypoint"], "id": row["id"], "description": row["search_description"]}],
        "more": False,
    }
    assert lookup.search(tmp_path, "unlisted", exact=exact, limit=1, details=True) == {"matches": [], "more": False}
    (tmp_path / row["entrypoint"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        lookup.search(tmp_path, query, exact=exact, limit=1, details=True)


def test_details_preserve_shortlist_and_pagination(tmp_path, library):
    save(tmp_path, library)
    compact = lookup.search(tmp_path, "shared", exact=False, limit=2)
    detailed = lookup.search(tmp_path, "shared", exact=False, limit=2, details=True)
    assert detailed["more"] is compact["more"] is True
    assert [row["entrypoint"] for row in detailed["matches"]] == [row["entrypoint"] for row in compact["matches"]]
    assert [row["id"] for row in detailed["matches"]] == ["example-alpha", "example-beta"]


@pytest.mark.parametrize("key", ["entrypoint", "id"])
def test_duplicate_identity_is_not_silently_overwritten(tmp_path, library, key):
    library["skills"][1][key] = library["skills"][0][key]
    save(tmp_path, library)
    with pytest.raises(ValueError, match="duplicate library entry"):
        lookup.search(tmp_path, "beta", exact=False, limit=3)


@pytest.mark.parametrize("key", ["entrypoint", "maintained_entrypoint"])
def test_rejects_an_unrelated_route_even_if_it_is_in_the_manifest(tmp_path, library, key):
    library["skills"][0][key] = "library/../something.md"
    library["files"]["library/../something.md"] = {}
    save(tmp_path, library)
    with pytest.raises(ValueError, match="entry|path"):
        lookup.search(tmp_path, "alpha", exact=False, limit=3)


def test_refuse_duplicate_json_and_over_budget_reads(tmp_path, library, monkeypatch):
    save(tmp_path, library)
    manifest = tmp_path / "package-manifest.json"
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text('{"variant": "original",' + text[1:], encoding="utf-8")
    with pytest.raises(ValueError, match="Repeated"):
        lookup.search(tmp_path, "task", exact=False, limit=3)
    save(tmp_path, library)
    monkeypatch.setattr(lookup, "MAX_INSTRUCTIONS", 32)
    with pytest.raises(ValueError, match="size"):
        lookup.search(tmp_path, "task", exact=False, limit=3)
    monkeypatch.setattr(lookup, "MAX_MANIFEST", 8)
    with pytest.raises(ValueError, match="size"):
        lookup.search(tmp_path, "task", exact=False, limit=3)


@pytest.mark.parametrize(("query", "limit"), [("  ", 1), ("x" * 4097, 3), ("alpha", 0), ("alpha", 6)])
def test_bad_arguments_refused_before_file_access(tmp_path, query, limit):
    with pytest.raises(ValueError, match="4096"):
        lookup.search(tmp_path, query, exact=False, limit=limit)


def test_eligibility_study_preserves_conditions_and_charges_misses():
    root = Path(__file__).resolve().parents[1]
    study = runpy.run_path(str(root / "artifacts/research/2026-12-27/skill-routing/verify.py"))
    scores = study["verify"]()
    for panel in scores.values():
        combined = panel["all"]
        assert combined["conditions"] == panel["available"]["conditions"] + panel["unavailable"]["conditions"]
        for method in ("filtered", "recommend"):
            assert sum(combined[method].values()) == combined["conditions"]
            assert panel["unavailable"][method]["hits"] == 0
        assert combined["filtered"]["hits"] - combined["recommend"]["hits"] == combined["losses"] - combined["gains"]
    example = study["summarize"](["+HX-UU", "+UH+HX", "+HB-UX"])["both"]
    assert example["all"]["losses"] == 3 and example["all"]["gains"] == 1
    assert example["all"]["filtered"] == {"hits": 3, "unjudged": 3, "abstained": 0}
    assert example["all"]["recommend"] == {"hits": 1, "unjudged": 1, "abstained": 4}
    assert example["break_even"] == 1


@pytest.mark.parametrize(
    ("pair", "labels", "hit"),
    [("+HH", 1, 1), ("-HH+UX", 1, 1), ("+HU-UU", 1, 0), ("+UX+UH", 1, 1), ("+HH-UX", 1, 0), ("+UX-UU", 1, 1)],
)
def test_eligibility_study_rejects_impossible_pairs(pair, labels, hit):
    root = Path(__file__).resolve().parents[1]
    study = runpy.run_path(str(root / "artifacts/research/2026-12-27/skill-routing/verify.py"))
    with pytest.raises(ValueError):
        study["validate"](pair, (labels, 0, hit))


def test_sparse_retrieval_recounts_disjoint_panels_and_rejects_impossible_offers(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(root)
    folder = root / "artifacts/research/2026-12-28/sparse-retrieval"
    study = runpy.run_path(str(folder / "verify.py"))
    scores = study["verify"]()
    for method in ("winner", "second", "pair"):
        total = scores["both"][method]
        for metric, count in total.items():
            assert count == scores["first"][method][metric] + scores["second"][method][metric]
        assert total["without_label"] <= total["unjudged"]
    assert scores["both"]["pair"] == {"hits": 456, "unjudged": 1406, "without_label": 1283}
    raw = (folder / "hits.tsv").read_bytes()
    header, row, rest = raw.split(b"\n", 2)
    key, _ = row.split(b"\t", 1)
    for bad in (b"1\tH\tU\t.", b"12\tN\t.\t.", b"1\t.\tU\tH", b"2\t.\t.\tU", b"0\t.\t.\t.", b"2\t?\t.\t."):
        with pytest.raises(ValueError):
            study["summarize"](b"\n".join((header, key + b"\t" + bad, rest)), set())
    with pytest.raises(ValueError, match="Invalid query"):
        study["summarize"](raw, {key.decode()})
    with pytest.raises(ValueError, match="Prediction drift"):
        study["grade"]({}, None, {}, set())


def test_focused_study_recognizes_only_replayed_launchers(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(root)
    study = root / "artifacts/research/2026-12-18/focused-retrieval"
    checker = runpy.run_path(str(study / "verify.py"))
    checker["verify"]()
    digest = checker["v"]["file_digest"]
    launcher = Path("tools/_installed_search.py")
    previous = json.loads((study / "scores.json").read_bytes())["files"][launcher.as_posix()]
    monkeypatch.setitem(checker["v"], "file_digest", lambda path: previous if path == launcher else digest(path))
    checker["verify"]()
    monkeypatch.setitem(checker["v"], "file_digest", lambda path: "0" * 64 if path == launcher else digest(path))
    with pytest.raises(ValueError, match="Unverified search launcher"):
        checker["verify"]()


def test_skillret_summary_rebuilds_and_rejects_an_impossible_hit():
    root = Path(__file__).resolve().parents[1]
    study = root / "artifacts/research/2026-12-15/installed-skill-search"
    checker = runpy.run_path(str(study / "verify.py"))
    ref = checker["reference"](root)
    raw = (study / "hits.tsv").read_bytes()
    assert checker["summarize"](raw, ref) == json.loads((study / "results.json").read_bytes())
    lines = raw.splitlines(keepends=True)
    lines[1] = lines[1].rsplit(b"\t", 1)[0] + b"\t32\n"
    with pytest.raises(ValueError, match="Invalid relevance mask"):
        checker["summarize"](b"".join(lines), ref)


@pytest.mark.parametrize("details", [False, True])
def test_overlap_uses_distinct_normalized_terms_in_one_pass(tmp_path, library, monkeypatch, details):
    save(tmp_path, library)
    query = "THE BETA beta shared HiddenBeta unmatched"
    reads = []
    original = lookup._read

    def observe(root, path, budget):
        reads.append(path)
        return original(root, path, budget)

    monkeypatch.setattr(lookup, "_read", observe)
    options = dict(exact=False, limit=2, details=details)
    ordinary = lookup.search(tmp_path, query, **options)
    expected_reads, reads = reads, []
    result = lookup.search(tmp_path, query, explain=True, **options)
    assert reads == expected_reads
    assert "hiddenbeta" not in json.dumps(result).lower()
    assert "unmatched" not in json.dumps(result).lower()
    assert result["more"] is True
    assert result["matches"][0]["entrypoint"].endswith("/beta/SKILL.md")
    assert result["matches"][0].pop("overlap") == {"scope": 2, "instructions_only": 1, "missing": 1}
    assert result["matches"][1].pop("overlap") == {"scope": 1, "instructions_only": 0, "missing": 3}
    assert result == ordinary


def test_overlap_does_not_hide_instruction_only_hits_or_ignore_changed_files(tmp_path, library):
    save(tmp_path, library)

    def explain(query):
        return lookup.search(tmp_path, query, exact=False, limit=1, explain=True)

    result = explain("hiddenbeta")
    assert result["matches"][0]["overlap"] == {"scope": 0, "instructions_only": 1, "missing": 0}
    assert explain("the and") == {"matches": [], "more": False}
    assert explain("citationdecorator") == {"matches": [], "more": False}
    (tmp_path / library["skills"][-1]["maintained_entrypoint"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        explain("hiddenbeta")


def test_exact_id_does_not_have_a_task_explanation(tmp_path, capsys):
    with pytest.raises(ValueError, match="--task"):
        lookup.search(tmp_path, "example-alpha", exact=True, limit=1, explain=True)
    assert lookup.main(["--id", "example-alpha", "--explain"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "--task" in json.loads(captured.err)["error"]


@pytest.mark.parametrize(
    ("text", "extra", "expected"),
    [
        ("alpha library version", [], ["trace-compatibility"]),
        ("alpha API availability", ["write-tests"], ["trace-compatibility"]),
        ("alpha versioned documentation", ["run-tests"], ["trace-compatibility", "verify-compatibility"]),
        ("alpha API documentation", ["run-tests"], []),
    ],
)
def test_versioned_lookup_requires_topic_and_explicit_test_execution(tmp_path, library, text, extra, expected):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills/verify-versioned-documentation"
    rules = json.loads((root / "references/actions.json").read_bytes())
    declare_actions(tmp_path, library, "alpha", rules)
    save(tmp_path, library)
    capabilities = ["read-code", "read-tests", *extra]
    result = lookup.search(tmp_path, text, exact=False, limit=1, can=capabilities, recommend=True, details=True)
    assert result["decision"] == ("candidate" if expected else "no_topic")
    assert [label for match in result["matches"] for label in match["procedures"]] == expected
    assert first_result(tmp_path, text, recommend=True)["decision"] == "unavailable"


@pytest.mark.parametrize(
    ("text", "actions", "decision", "procedures"),
    [
        ("alpha useEffect cleanup", ["read-prompt"], "unavailable", []),
        ("alpha component requests", ["read-code"], "no_topic", []),
        ("alpha React keyboard focus", ["read-code"], "candidate", ["trace-ui"]),
        ("alpha React refresh", ["read-code", "run-tests"], "candidate", ["trace-ui"]),
        ("alpha React hooks", ["read-code", "read-tests", "edit-code"], "candidate", ["change-ui", "trace-ui"]),
        ("alpha StrictMode", ["read-code", "read-tests", "write-tests"], "candidate", ["test-ui", "trace-ui"]),
        ("alpha React fetch", ["read-code", "read-tests", "run-tests"], "candidate", ["trace-ui", "verify-ui"]),
    ],
)
def test_react_procedures_respect_scope_and_available_actions(tmp_path, library, text, actions, decision, procedures):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills/frontend-patterns-current"
    rules = json.loads((root / "references/actions.json").read_bytes())
    declare_actions(tmp_path, library, "alpha", rules)
    save(tmp_path, library)
    result = lookup.search(tmp_path, text, exact=False, limit=1, can=actions, recommend=True)
    assert result["decision"] == decision
    assert [label for match in result["matches"] for label in match["procedures"]] == procedures
    guide = (root / "SKILL.md").read_text(encoding="utf-8")
    assert all(f"`{label}`" in guide for label in procedures)


@pytest.mark.parametrize(
    ("skill", "topic", "reviews", "inspect", "extra"),
    [
        (
            "bash-script-generator-current",
            "write Bash",
            ["draft-script"],
            "trace-caller",
            {"edit-code": "edit-script", "run-tests": "verify-script"},
        ),
        (
            "bash-script-validator-current",
            "review shell",
            ["review-shell"],
            "inspect-shell",
            {"write-tests": "test-shell", "run-tests": "verify-shell"},
        ),
        (
            "makefile-generator-cpp",
            "C++ Makefile",
            ["draft-rules"],
            "trace-build",
            {"edit-code": "edit-build", "run-tests": "verify-build"},
        ),
        (
            "makefile-validator-current",
            "check Makefile",
            ["review-rules"],
            "inspect-graph",
            {"write-tests": "test-rebuild", "run-tests": "verify-rebuild"},
        ),
        (
            "e2e-testing-current",
            "Playwright response events",
            ["review-wait"],
            "trace-journey",
            {"write-tests": "write-journey", "run-tests": "diagnose-journey"},
        ),
        (
            "webapp-testing-current",
            "local application setup",
            ["review-instance-plan"],
            "trace-startup",
            {"write-tests": "write-instance-check", "run-tests": "run-local-journey"},
        ),
        (
            "verification-loop-shell-status",
            "JUnit",
            ["review-reported-outcome"],
            "plan-verification",
            {"run-pytest": "verify-pytest-cases", "run-tests": "verify-change"},
        ),
        (
            "eval-harness-integrity",
            "paired outcomes",
            ["review-comparison", "review-outcomes"],
            "inspect-grader",
            {"run-tests": "qualify-grader"},
        ),
        (
            "repository-conventions-current",
            "repository conventions",
            ["review-profile"],
            "resolve-setting",
            {"run-tests": "verify-selection", "run-pytest": "check-discovery"},
        ),
        (
            "claude-md-generator-current",
            "AGENTS.md",
            ["review-instructions"],
            "trace-commands",
            {"run-tests": "verify-commands"},
        ),
        (
            "context-budget-current",
            "context budget",
            ["review-load"],
            "trace-context",
            {"run-tests": "repeat-check"},
        ),
        (
            "strategic-compact-resume",
            "session handoff",
            ["prepare-handoff"],
            "verify-inputs",
            {"run-tests": "recheck-result"},
        ),
    ],
)
def test_review_inspection_editing_and_execution_are_independent(
    tmp_path, library, skill, topic, reviews, inspect, extra
):
    root = Path(__file__).resolve().parents[1] / "included/improved/skills" / skill
    rules = json.loads((root / "references/actions.json").read_bytes())
    declare_actions(tmp_path, library, "alpha", rules)
    save(tmp_path, library)
    guide = (root / "SKILL.md").read_text(encoding="utf-8")
    assert all(f"`{label}`" in guide for label in (*reviews, inspect, *extra.values()))
    rows = lookup.entries(library)
    flags = ["read-prompt", "read-code", "read-tests", "edit-code", "write-tests", "run-tests", "run-pytest"]
    for enabled in itertools.product((False, True), repeat=len(flags)):
        actions = {name for name, active in zip(flags, enabled, strict=True) if active}
        expected = list(reviews) if "read-prompt" in actions else []
        if actions >= {"read-code", "read-tests"}:
            expected.append(inspect)
            expected.extend(label for permission, label in extra.items() if permission in actions)
        allowed, _ = lookup.eligible(tmp_path, library, rows, actions)
        assert allowed.get("example-alpha", []) == sorted(expected)

    def suggest(query: str) -> dict[str, Any]:
        return lookup.search(tmp_path, query, exact=False, limit=1, can=["read-prompt"], recommend=True)

    assert suggest(f"alpha {topic}")["matches"][0]["procedures"] == reviews
    for unrelated in ("alpha Python files", "alpha trial"):
        assert suggest(unrelated)["decision"] == "no_topic"
