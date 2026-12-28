"""Replay and corruption tests of the shipped aggregate-only comparison."""

from __future__ import annotations

import json
import runpy
import xml.etree.ElementTree as ET
from math import comb
from pathlib import Path
from typing import Any

import muse_aime as aime
import muse_scorecard as cards
import pytest


def test_published_comparison() -> None:
    report = cards.measure((cards.REPORT / "measurements.csv").read_bytes())
    assert len(cards.schedule()) == 80
    assert sum(item["metrics"]["primary"]["measured_pairs"] for item in report.values()) == 40
    assert all(item["metrics"]["primary"]["unresolved"] == 0 for item in report.values())
    svg = ET.fromstring(cards.chart(report))
    labels = [node.text for node in svg.iter("{http://www.w3.org/2000/svg}text")]
    assert all(family in labels for family in cards.FAMILIES)
    assert len([text for text in labels if text and text.endswith("%")]) == 12
    assert cards.main(["--check", "--json"]) == 0


def test_complete_chart_reconciles_every_pair() -> None:
    report = cards.all_studies()
    assert sum(row["metrics"]["primary"]["measured_pairs"] for row in report.values()) == 140
    assert report["AIME 2025"]["metrics"]["primary"]["measured_pairs"] == 30
    assert report["AIME 2026"]["metrics"]["primary"]["measured_pairs"] == 30
    for row in report.values():
        counts = row["outcomes"]
        score = row["metrics"]["primary"]
        assert min(counts.values()) >= 0
        assert sum(counts.values()) == score["measured_pairs"]
        assert counts["both_pass"] + counts["skill_only"] == score["collection"]
        assert counts["both_pass"] + counts["baseline_only"] == score["default"]
    assert cards.main(["--all-studies", "--check", "--json"]) == 0
    svg = ET.fromstring(cards.OVERVIEW.read_bytes())
    labels = [node.text for node in svg.iter("{http://www.w3.org/2000/svg}text")]
    assert all(family in labels for family in report)
    assert "Task counts" in labels
    assert [int(label) for label in labels if label and label.isdecimal()] == [
        row["outcomes"][key]
        for row in report.values()
        for key in ("both_pass", "skill_only", "baseline_only", "both_fail")
    ]
    assert any(label and "Formatting may explain" in label for label in labels)
    assert len([text for text in labels if text and text.endswith("%")]) == 2 * len(report)


@pytest.mark.parametrize("kind", ["extra", "missing", "wrong_arm", "over", "invalid", "unrelated", "split"])
def test_invalid_public_rows(kind: str) -> None:
    lines = (cards.REPORT / "measurements.csv").read_text(encoding="utf-8").splitlines()
    if kind == "missing":
        lines.pop()
    elif kind == "extra":
        lines.append(lines[-1])
    else:
        n = -1 if kind == "unrelated" else 1
        row = lines[n].split(",")
        if kind == "over":
            row[9] = "4097"
        elif kind == "wrong_arm":
            row[2] = "collection"
        elif kind == "invalid":
            row[3] = "2"
        elif kind == "split":
            row[3:5] = ["1", "0"]
        else:
            row[4] = "0"
        lines[n] = ",".join(row)
    with pytest.raises(ValueError):
        cards.measure("\n".join(lines).encode())


def test_detect_chart_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "measurements.csv").write_bytes((cards.REPORT / "measurements.csv").read_bytes())
    (tmp_path / "review.json").write_bytes((cards.REPORT / "review.json").read_bytes())
    monkeypatch.setattr(cards, "REPORT", tmp_path)
    assert cards.main([]) == 0
    target = tmp_path / "comparison.svg"
    target.write_bytes(b"edited")
    assert cards.main(["--check"]) == 1
    assert target.read_bytes() == b"edited"


def test_reject_cost_change_even_if_bars_match(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lines = (cards.REPORT / "measurements.csv").read_text(encoding="utf-8").splitlines()
    fields = lines[1].split(",")
    fields[-1] = str(int(fields[-1]) + 1)
    lines[1] = ",".join(fields)
    raw = ("\n".join(lines) + "\n").encode()
    assert cards.chart(cards.measure(raw)) == (cards.REPORT / "comparison.svg").read_bytes()
    (tmp_path / "measurements.csv").write_bytes(raw)
    (tmp_path / "review.json").write_bytes((cards.REPORT / "review.json").read_bytes())
    monkeypatch.setattr(cards, "REPORT", tmp_path)
    assert cards.main([]) == 1
    assert not (tmp_path / "comparison.svg").exists()


@pytest.mark.parametrize("kind", ["source", "plan", "guide", "count", "grade", "percent", "alternate"])
def test_reject_inconsistent_writing_grades(kind: str, tmp_path: Path) -> None:
    _, folder, cohort, digest = cards.WRITING[0]
    original = cards.REPORT.parent / folder / "grades.json"
    data = json.loads(original.read_bytes())
    if kind == "source":
        data["native_source"] = "other"
    elif kind == "plan":
        data["plan_sha256"] = cards.WRITING[1][3]
    elif kind == "guide":
        data["guide_sha256"] = "0" * 64
    elif kind == "count":
        data["grades_in_assignment_order"].pop()
    elif kind == "grade":
        data["grades_in_assignment_order"][0][1] = 1
    elif kind == "percent":
        data["strict_instruction"]["percent"]["default"] = 100
    else:
        data["grades_in_assignment_order"].reverse()
    path = tmp_path / "grades.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    # Reordering can preserve every aggregate. Other cases exercise the checks after admission.
    review = json.loads(original.with_name("review.json").read_bytes())
    if kind != "alternate":
        review["public_grades_sha256"] = cards.sha256(path.read_bytes())
    path.with_name("review.json").write_text(json.dumps(review), encoding="utf-8")
    with pytest.raises(ValueError):
        cards.writing_report(path, cohort, digest)


@pytest.mark.parametrize("kind", ["source", "dataset", "missing", "extra", "type", "changed", "truncation", "flag"])
def test_reject_inconsistent_math_export(tmp_path: Path, kind: str) -> None:
    directory = cards.REPORT.parent / "muse-aime"
    data = json.loads((directory / "grades.json").read_bytes())
    grades = data["grades_in_assignment_order"]
    if kind == "source":
        data["native_source"] = "unverified"
    elif kind == "dataset":
        data["dataset_revision"] = "changed"
    elif kind == "missing":
        grades.pop()
        data["truncated_in_assignment_order"].pop()
    elif kind == "extra":
        grades.append(False)
        data["truncated_in_assignment_order"].append(False)
    elif kind == "type":
        grades[0] = int(grades[0])
    elif kind == "changed":
        grades[-1] = not grades[-1]
    elif kind == "truncation":
        data["usage"]["collection"]["truncated"] += 1
    else:
        data["truncated_in_assignment_order"][1] = 1
    body = cards.encode(data)
    review = {"plan_sha256": cards.AIME_PLAN, "public_grades_sha256": cards.sha256(body)}
    (tmp_path / "review.json").write_bytes(cards.encode(review))
    path = tmp_path / "grades.json"
    path.write_bytes(body)
    with pytest.raises(ValueError):
        cards.math_report(path)


@pytest.fixture
def randomized_math() -> dict[str, Any]:
    def metric(default: set[int], collection: set[int]) -> dict[str, Any]:
        return cards.compare(
            [{"default": {"hit": i in default}, "collection": {"hit": i in collection}} for i in range(30)], "hit"
        )

    # Collection leads row 0 and follows on row 1. Both win, but only row 1 is literal.
    # The third response is the only truncation. Alternation would charge it to collection.
    # Either choice of opposite orders gives a net of ±2. Split the 28 ties evenly.
    extreme = 2 * comb(28, 14)
    total = comb(30, 15)
    return {
        "scope": "public_development",
        "plan_sha256": cards.AIME26_PLAN,
        "records_sha256": cards.sha256(b"synthetic serial run"),
        "native_source": aime.HARNESS,
        "dataset_revision": aime.AIME26_DATASET,
        "guide_sha256": aime.GUIDE,
        "guided_first_rows": list(aime.GUIDED_FIRST),
        "grades_in_assignment_order": [True, False, False, True] + [False] * 56,
        "truncated_in_assignment_order": [False, False, True] + [False] * 57,
        "exact_match": metric(set(), {0, 1}),
        "usage": {
            "default": dict(truncated=1, prompt_tokens=300, generated_tokens=4386, elapsed_ms=9000),
            "collection": dict(truncated=0, prompt_tokens=900, generated_tokens=300, elapsed_ms=1000),
        },
        "randomization": {
            "observed_net": 2,
            "as_extreme": extreme,
            "assignments": total,
            "p_two_sided": extreme / total,
        },
        "delivery": {
            "format_compliant": [False] * 3 + [True, True] + [False] * 55,
            "literal_correct": [False] * 3 + [True] + [False] * 56,
            "format": metric({2}, {1}),
            "literal": metric(set(), {1}),
        },
    }


def write_randomized_math(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "grades.json"
    body = cards.encode(data)
    path.write_bytes(body)
    review = {
        "plan_sha256": cards.AIME26_PLAN,
        "records_sha256": cards.sha256(b"synthetic serial run"),
        "public_grades_sha256": cards.sha256(body),
    }
    (tmp_path / "review.json").write_bytes(cards.encode(review))
    return path


def test_randomized_math_replay(tmp_path: Path, randomized_math: dict[str, Any]) -> None:
    path = write_randomized_math(tmp_path, randomized_math)
    report = cards.math_report(path, study="aime26")
    assert report["arms"] == randomized_math["usage"]
    assert report["randomization"] == randomized_math["randomization"]
    assert report["metrics"] == {
        "primary": randomized_math["exact_match"],
        "format": randomized_math["delivery"]["format"],
        "literal": randomized_math["delivery"]["literal"],
    }
    with pytest.raises(ValueError):
        cards.math_report(path)
    review = {"plan_sha256": cards.AIME_PLAN, "public_grades_sha256": cards.sha256(path.read_bytes())}
    (tmp_path / "review.json").write_bytes(cards.encode(review))
    with pytest.raises(ValueError):
        cards.math_report(path, study="aime26")
    write_randomized_math(tmp_path, randomized_math)
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError):
        cards.math_report(path, study="aime26")


@pytest.mark.parametrize(
    ("keys", "value"),
    [
        (("dataset_revision",), aime.DATASET),
        (("records_sha256",), cards.sha256(b"different records")),
        (("plan_sha256",), cards.AIME_PLAN),
        (("guided_first_rows",), list(range(1, 30, 2))),
        (("guided_first_rows", 0), False),
        (("grades_in_assignment_order", 0), False),
        (("grades_in_assignment_order", 0), 1),
        (("usage", "default", "truncated"), True),
        (("truncated_in_assignment_order", 2), False),
        (("randomization", "p_two_sided"), 1.0),
        (("randomization", "observed_net"), 2.0),
        (("delivery", "literal_correct", 3), False),
        (("delivery", "format_compliant", 4), False),
        (("delivery", "literal_correct", 3), 1),
        (("delivery", "format_compliant", 4), 1),
        (("delivery", "literal", "wins"), 0),
        (("delivery", "format", "losses"), 0),
    ],
)
def test_reject_inconsistent_randomized_math(
    tmp_path: Path, randomized_math: dict[str, Any], keys: tuple[str | int, ...], value: object
) -> None:
    field: Any = randomized_math
    for key in keys[:-1]:
        field = field[key]
    field[keys[-1]] = value
    path = write_randomized_math(tmp_path, randomized_math)
    with pytest.raises(ValueError):
        cards.math_report(path, study="aime26")


def test_math_table_matches_public_pairs() -> None:
    directory = cards.REPORT.parent / "muse-aime"
    data = json.loads((directory / "grades.json").read_bytes())
    grades = data["grades_in_assignment_order"]
    assert len(grades) == 60
    pairs = [grades[n : n + 2] if n % 4 == 0 else grades[n : n + 2][::-1] for n in range(0, 60, 2)]
    both, wins, losses, neither = [
        pairs.count(pair) for pair in ([True, True], [False, True], [True, False], [False, False])
    ]
    text = (directory / "README.md").read_text(encoding="utf-8")
    assert f"| {both} | {wins} | {losses} | {neither} |" in text
    a, b = both + losses, both + wins
    assert f"| {a}/30 ({100 * a / 30:.2f}%) | {b}/30 ({100 * b / 30:.2f}%) | {100 * (b - a) / 30:+.2f} |" in text
    flags = data["exploratory_format_checks"]
    for key in ("ascii_digits_only", "failed_last_digit_run_matches_target"):
        assert len(flags[key]) == len(grades)
        assert all(type(v) is bool for v in flags[key])
    baseline = [i if i % 4 == 0 else i + 1 for i in range(0, 60, 2)]
    guided = [i ^ 1 for i in baseline]
    matches = flags["failed_last_digit_run_matches_target"]
    assert not any(hit and passed for hit, passed in zip(matches, grades, strict=True))
    assert sum(matches[i] and grades[i ^ 1] for i in baseline) == wins == 9
    assert [sum(matches[i] for i in arm) for arm in (baseline, guided)] == [12, 1]
    assert [sum(flags["ascii_digits_only"][i] for i in arm) for arm in (baseline, guided)] == [7, 18]
    for subset in (pairs[::2], pairs[1::2]):
        cells = [subset.count(pair) for pair in ([True, True], [False, True], [True, False], [False, False])]
        assert "| " + " | ".join(map(str, cells)) + " |" in text
    for i, truncated in enumerate(data["truncated_in_assignment_order"]):
        if truncated:
            assert pairs[i // 2] == [False, False]


def test_installed_python_results_are_separate_and_reproducible() -> None:
    report = cards.transfer_study()
    assert tuple(report) == cards.FAMILIES[:2]
    assert cards.main(["--python-transfer", "--check", "--json"]) == 0
    assert sum(row["metrics"]["primary"]["measured_pairs"] for row in report.values()) == 24
    svg = ET.fromstring((cards.TRANSFER / "comparison.svg").read_bytes())
    labels = [node.text for node in svg.iter("{http://www.w3.org/2000/svg}text")]
    assert "Task counts" in labels and "Muse · installed Python guide" in labels
    assert [int(label) for label in labels if label and label.isdecimal()] == [
        row["outcomes"][k] for row in report.values() for k in ("both_pass", "skill_only", "baseline_only", "both_fail")
    ]
    for item in report.values():
        assert set(item["metrics"]) == {"primary", "base", "raw_plus", "raw_base"}
        assert all(m["measured_pairs"] == 12 and not m["unresolved"] for m in item["metrics"].values())
    with pytest.raises(ValueError):
        cards.measure((cards.TRANSFER / "measurements.csv").read_bytes())
    with pytest.raises(ValueError):
        cards.measure((cards.REPORT / "measurements.csv").read_bytes(), python_only=True)


@pytest.mark.parametrize("change", ["plan", "messages", "reset", "elapsed", "raw", "primary", "decision", "run"])
def test_reject_inconsistent_transfer_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    for name in ("review.json", "measurements.csv", "controls.json", "isolation.json", "summary.json"):
        (tmp_path / name).write_bytes((cards.TRANSFER / name).read_bytes())
    monkeypatch.setattr(cards, "TRANSFER", tmp_path)
    if change == "elapsed":
        path = tmp_path / "measurements.csv"
        lines = path.read_text("utf8").splitlines()
        head, ms = lines[1].rsplit(",", 1)
        lines[1] = f"{head},{int(ms) + 1}"
        path.write_bytes(("\n".join(lines) + "\n").encode())
    else:

        def update(name: str, field: str, value: Any) -> None:
            p = tmp_path / name
            doc = json.loads(p.read_bytes())
            doc[field] = value
            p.write_bytes(cards.encode(doc))

        if change in ("plan", "messages"):
            update("controls.json", change + "_sha256", "1" * 64)
        elif change == "run":
            update("review.json", "records_sha256", "2" * 64)
        elif change == "reset":
            update("isolation.json", "server_reset_verified", True)
            update("review.json", "isolation_sha256", cards.sha256((tmp_path / "isolation.json").read_bytes()))
        else:
            p = tmp_path / "summary.json"
            doc = json.loads(p.read_bytes())
            if change == "decision":
                name = "advance_to_larger_development_study"
                doc[name] = not doc[name]
            else:
                metric = "extracted" if change == "primary" else "raw"
                doc["datasets"]["HumanEval"]["metrics"][metric]["wins"] += 1
            p.write_bytes(cards.encode(doc))
    assert cards.main(["--python-transfer"]) == 1
    assert not (tmp_path / "comparison.svg").exists()


def test_extended_results_count_pairs_before_explaining_failures():
    first = cards.original_studies()
    transfer = cards.transfer_study()
    assert "diagnostics" not in first["GSM8K"]
    for study in (first, transfer):
        for family in cards.FAMILIES[:2]:
            diag = study[family]["diagnostics"]
            for form in ("raw", "extracted"):
                assert sum(r["pairs"] for r in diag[form]) == 12
                assert not any(r["default_truncated"] or r["collection_truncated"] for r in diag[form])
    first_mbpp = first["MBPP+"]["diagnostics"]
    assert {r["default"]: r["pairs"] for r in first_mbpp["extracted"]} == {"pass": 11, "base_failed": 1}
    assert [r["default"] for r in first_mbpp["raw"]] == ["pass"]
    for family, failures in (("HumanEval+", 1), ("MBPP+", 3)):
        diag = transfer[family]["diagnostics"]
        assert diag["raw"] == diag["extracted"]
        both = [r for r in diag["raw"] if r["default"] == r["collection"] == "base_only"]
        assert len(both) == 1 and both[0]["pairs"] == failures
        for arm in cards.ARMS:
            assert diag["extraction_changes"][arm] == {"improved": 0, "worsened": 0}


def test_extraction_changes_and_truncation_cannot_cancel_out():
    lines = (cards.TRANSFER / "measurements.csv").read_text(encoding="utf-8").splitlines()
    for pos, grades in [(1, "0,0,1,1,1"), (2, "0,0,1,1,1"), (5, "1,1,0,1,0"), (6, "1,1,0,0,0")]:
        values = lines[pos].split(",")
        values[3:8] = grades.split(",")
        lines[pos] = ",".join(values)
    result = cards.measure(("\n".join(lines) + "\n").encode(), python_only=True)["HumanEval+"]
    diag = result["diagnostics"]
    assert diag["extraction_changes"] == {arm: {"improved": 1, "worsened": 1} for arm in cards.ARMS}
    assert any(r["default"] == r["collection"] == "base_failed" and r["both_truncated"] == 1 for r in diag["extracted"])
    assert result["metrics"]["primary"]["measured_pairs"] == 12


def test_library_study_reconciles_every_assignment() -> None:
    data = cards.library_study()
    assert tuple(data) == cards.LIBRARY_GROUPS
    measurements = json.loads((cards.LIBRARY / "measurements.json").read_bytes())["measurements"]
    assert len(measurements) == 64
    for i, group in enumerate(data.values()):
        rows = [r for pos, r in enumerate(measurements) if pos // 2 % 2 == i]
        assert group["metrics"]["primary"]["measured_pairs"] == sum(group["outcomes"].values()) == 16
        assert sum(item["pairs"] for item in group["diagnostics"]) == 16
        for arm in cards.ARMS:
            samples = [r for r in rows if r["condition"] == arm]
            assert len(samples) == 16
            assert group["metrics"]["primary"][arm] == sum(r["status"] == "pass" for r in samples)
            assert group["arms"][arm]["elapsed_ms"] == sum(r["elapsed_ms"] for r in samples)
        for arm in cards.ARMS:
            first = group["by_first_condition"][arm]
            pairs = [
                dict((r["condition"], r["status"]) for r in rows[i : i + 2])
                for i in range(0, len(rows), 2)
                if rows[i]["condition"] == arm
            ]
            assert first["measured_pairs"] == len(pairs) == 8
            for key, other in (("wins", "collection"), ("losses", "default")):
                assert first[key] == sum(p[other] == "pass" and list(p.values()).count("pass") == 1 for p in pairs)
            assert first["ties"] == sum((p["default"] == "pass") == (p["collection"] == "pass") for p in pairs)
    chart = cards.chart(data)
    assert b"0/16 unguided first and 6/16 guided first" in chart
    assert b"BigCodeBench" in chart and b"Publisher extraction" not in chart
    assert (cards.LIBRARY / "comparison.svg").read_bytes() == chart
    assert cards.main(["--library-functions", "--check", "--json"]) == 0


@pytest.mark.parametrize(
    "change",
    [
        "digest",
        "missing",
        "extra",
        "metadata",
        "elapsed",
        "summary",
        "order",
        "reset",
        "controls",
        "plan",
        "messages",
        "trace",
        "receipts",
        "condition",
        "usage",
        "truncation",
        "delta",
        "counts",
    ],
)
def test_library_comparison_rejects_drift(tmp_path, monkeypatch, change):
    review = json.loads((cards.LIBRARY / "review.json").read_bytes())
    record = json.loads((cards.LIBRARY / "measurements.json").read_bytes())
    audit = record["isolation"]
    rows = record["measurements"]
    if change == "missing":
        rows.pop()
    elif change == "extra":
        rows.append(rows[0])
    elif change == "metadata":
        rows[0]["text"] = "private data"
    elif change == "elapsed":
        rows[0]["elapsed_ms"] = True
    elif change == "summary":
        summary = record["summary"]
        summary["advance_to_validation"] = not summary["advance_to_validation"]
    elif change == "order":
        rows[1], rows[0] = rows[0], rows[1]
    elif change == "reset":
        audit["server_reset_verified"] = True
    elif change == "controls":
        record["controls_sha256"] = "0" * 64
    elif change == "receipts":
        record["receipts_sha256"] = "0" * 64
    elif change == "condition":
        rows[0]["condition"] = "unknown"
    elif change == "usage":
        rows[0]["generated_tokens"] = 0
    elif change == "truncation":
        rows[0]["finish_reason"] = "unknown"
    elif change == "delta":
        audit["paired_prompt_token_deltas"] = {"0": 32}
    elif change == "counts":
        audit["cached_tokens_histogram"]["default"] = {"0": 31}
    elif change != "digest":
        key = {"plan": "plan_sha256", "messages": "messages_sha256", "trace": "records_sha256"}[change]
        audit[key] = "0" * 64
    content = cards.encode(record)
    review["artifacts"]["measurements.json"] = cards.sha256(content) if change != "digest" else "0" * 64
    (tmp_path / "measurements.json").write_bytes(content)
    (tmp_path / "review.json").write_bytes(cards.encode(review))
    monkeypatch.setattr(cards, "LIBRARY", tmp_path)
    assert cards.main(["--library-functions"]) == 1
    assert not (tmp_path / "comparison.svg").exists()


def test_first_condition_reconciles_every_published_primary_pair() -> None:
    report = cards.order_report()
    assert len(report) == 14
    assert sum(item["metrics"]["primary"]["measured_pairs"] for item in report.values()) == 196
    for row in report.values():
        primary = row["metrics"]["primary"]
        split = row["by_first_condition"]
        assert set(split) == set(cards.ARMS)
        for key in ("measured_pairs", "wins", "losses", "ties", "unresolved", *cards.ARMS):
            assert primary[key] == sum(part[key] for part in split.values())
        for part in split.values():
            assert part["measured_pairs"] * 2 == primary["measured_pairs"]
            assert part["collection"] - part["default"] == part["wins"] - part["losses"]
            assert part["percent"]["default"] == round(100 * part["default"] / part["measured_pairs"], 2)

    # The same total can hide different scores or opposite changes within each schedule.
    for family, expected in {
        "MBPP+ · transfer": [(5, 6, 1, 0), (3, 3, 0, 0)],
        "IFEval · follow-up": [(11, 10, 0, 1), (12, 13, 1, 0)],
        "AIME 2026": [(6, 6, 1, 1), (10, 10, 1, 1)],
        "Other libraries": [(7, 7, 0, 0), (6, 7, 2, 1)],
    }.items():
        split = report[family]["by_first_condition"]
        assert [tuple(split[arm][key] for key in (*cards.ARMS, "wins", "losses")) for arm in cards.ARMS] == expected


def test_order_requires_balanced_complete_binary_pairs() -> None:
    d, g = cards.ARMS
    first = [(d, False), (g, True)]
    second = [(g, False), (d, True)]
    for invalid in ([], first, first * 2, first + second[:1], first + first[::-1] + first, first + [(d, True)] * 2):
        with pytest.raises(ValueError):
            cards.by_order(invalid)
    invalid_rows: list[Any] = [("other", True), (g, 1), (g, None)]
    for malformed in invalid_rows:
        with pytest.raises(ValueError):
            cards.by_order([*first, malformed, second[1]])
    split = cards.by_order(first + second)
    assert split[d]["wins"] == split[g]["losses"] == 1
    assert split[d]["delta_pp"] == 100 and split[g]["delta_pp"] == -100


def test_order_report_is_reproducible_and_check_is_read_only(tmp_path, monkeypatch, capsys) -> None:
    assert cards.main(["--order", "--check", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["pairs"] == 196 and len(data["families"]) == 14
    target = tmp_path / "order.md"
    monkeypatch.setattr(cards, "ORDER_REPORT", target)
    assert cards.main(["--order"]) == 0
    raw = target.read_bytes()
    text = raw.decode()
    assert all(family in text for family in data["families"])
    assert "12/14 (85.71%)" in text and "13/14 (92.86%)" in text
    assert "first" in text and "different tasks" in text
    target.write_bytes(raw.replace(b"12/14", b"13/14"))
    assert cards.main(["--order", "--check"]) == 1
    assert target.read_bytes() != raw
    with pytest.raises(SystemExit):
        cards.main(["--order", "--library-functions"])


def test_reject_order_totals_inconsistent_with_retained_pairs(monkeypatch) -> None:
    report = cards.all_studies()
    report["AIME 2026"]["by_first_condition"]["collection"]["wins"] += 1
    monkeypatch.setattr(cards, "all_studies", lambda: report)
    with pytest.raises(ValueError, match="Order totals"):
        cards.order_report()


def test_transfer_rehearsal_keeps_every_task_in_one_balanced_block() -> None:
    study = runpy.run_path(str(cards.LIBRARY.parent / "muse-request-order" / "verify.py"))
    schedule = [((family, pos), arm) for family, pos, arm in cards.schedule()[:48]]
    blocks = study["partition"]()
    study["validate"](blocks, schedule)
    assert sorted(p for block in blocks for p in block) == sorted(list(range(1, 49)) * 2)
    for block in blocks:
        first = [schedule[p - 1] for p in block[:8]]
        second = [schedule[p - 1] for p in block[8:]]
        assert first[::2] == second[1::2]
        assert first[1::2] == second[::2]
        assert len({(task[0], arm) for task, arm in first[::2]}) == 4

    for slot in zip(*blocks, strict=True):
        assert sum(schedule[p - 1][0][0] == "HumanEval+" for p in slot) == 3
        assert sum(schedule[p - 1][1] == "collection" for p in slot) == 3

    for change in ("dropped", "duplicate", "position", "period", "balance", "condition", "warmup", "alternation"):
        bad = [block[:] for block in blocks]
        source = schedule[:]
        if change == "dropped":
            bad.pop()
        elif change == "duplicate":
            bad[-1] = bad[0]
        elif change == "position":
            bad[0][0] = 0
        elif change == "period":
            bad[1][8:] = bad[1][:8]
        elif change == "balance":
            for i in (0, 1, 8, 9):
                # Exchange two HumanEval+ tasks with opposite leads across blocks.
                bad[0][i], bad[1][i + 6] = bad[1][i + 6], bad[0][i]
        elif change == "warmup":
            for i in (0, 1, 8, 9):
                bad[0][i], bad[0][i + 4] = bad[0][i + 4], bad[0][i]
        elif change == "alternation":
            for block in bad:
                for i in (0, 1, 8, 9):
                    block[i], block[i + 2] = block[i + 2], block[i]
        else:
            source[1] = source[0]
        with pytest.raises(ValueError):
            study["validate"](bad, source)
