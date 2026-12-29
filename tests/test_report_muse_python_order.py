"""Exercise the anonymous report offline. No model or publisher execution."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import report_muse_python_order as report
from _muse_pair import Pair


def first_wins() -> bytes:
    lines = [report.HEADER]
    layout = json.loads(report.order.REHEARSAL.read_bytes())["rehearsal"]["blocks"]
    for block, positions in enumerate(layout, 1):
        for i, original in enumerate(positions, 1):
            lines.append(f"{block:02},{i},{original},{i % 2},1,{1 - i % 2},1,0,180,90,1250")
    return ("\n".join(lines) + "\n").encode()


def test_order_can_reverse_despite_identical_averages() -> None:
    groups, comparison = report.calculate(first_wins())
    for name in ("HumanEval", "Mbpp"):
        dataset = comparison["datasets"][name]
        for metric, effect in (("extracted", 200), ("raw", -200), ("raw_base", 0), ("extracted_base", 0)):
            outcome = dataset["metrics"][metric]
            assert outcome["tasks"] == 12
            assert outcome["order_contrast_pp"] == effect
            assert outcome["mean_delta_pp"] == 0
            for arm in ("default", "collection"):
                assert outcome["changed_status"][arm] == (12 if effect else 0)
                assert dataset["usage"][arm] == dict(prompt_tokens=4320, generated_tokens=2160, truncated=0)
                assert comparison["elapsed_ms"][name][arm] == 30000
    for rows in groups.values():
        sensitivity = report.task_sensitivity(rows, "extracted")
        assert sensitivity["directions"]["reversed"] == 12
        assert sensitivity["directions"]["tied_twice"] == 0
        assert sensitivity["leave_one_task_out_pp"] == [0.0, 0.0]
        assert report.task_sensitivity(rows, "raw_base")["directions"]["tied_twice"] == 12
    image = report.chart(groups)
    assert image.count(b"+100.0 pp") == image.count(b"-100.0 pp") == 2
    assert image.count(b"12/12 (100.0%)") == image.count(b"0/12 (0.0%)") == 4


@pytest.mark.parametrize(
    "index,value", list(enumerate(("02", "2", "999", "2", "0", "1", "2", "-1", "0", "999999", "900001")))
)
def test_bad_row_rejected(index: int, value: str) -> None:
    lines = first_wins().splitlines()
    fields = lines[1].decode().split(",")
    if index == 5:
        fields[6] = "0"
    fields[index] = value
    lines[1] = ",".join(fields).encode()
    with pytest.raises(ValueError):
        report.calculate(b"\n".join(lines))


def test_sensitivity_keeps_both_periods_of_every_task_together() -> None:
    def pair(baseline: bool, guided: bool) -> Pair:
        return {"default": {"raw": baseline}, "collection": {"raw": guided}}

    win = pair(False, True)
    loss = pair(True, False)
    tie = pair(True, True)
    with pytest.raises(ValueError, match="two distinct tasks"):
        report.task_sensitivity([(win, win)], "raw")
    tasks = [(win, win), (loss, loss), (win, tie), (tie, loss), (win, loss), (tie, tie)]
    result = report.task_sensitivity(tasks, "raw")
    assert result["directions"] == {
        "won_twice": 1,
        "won_once": 1,
        "reversed": 1,
        "tied_twice": 1,
        "lost_once": 1,
        "lost_twice": 1,
    }
    assert result["mean_delta_pp"] == 0
    assert result["leave_one_task_out_pp"] == [-20.0, 20.0]


def test_exact_cohort_and_header_required() -> None:
    raw = first_wins()
    for data in (raw[1:], raw.rsplit(b"\n", 2)[0], raw + raw.splitlines()[-1], raw.replace(b",90,", b",90,,", 1)):
        with pytest.raises(ValueError):
            report.calculate(data)


@pytest.mark.parametrize("revised", [False, True])
def test_reviewed_comparison(
    revised: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selection = ["--revised"] if revised else []
    assert report.main([*selection, "--check", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["development_tasks"] == 24 and data["confirmation_tasks"] == 0
    proof = report.REVISED_STUDY if revised else report.STUDY
    assert data["study_sha256"] == json.loads(proof.read_bytes())["study_sha256"]
    effects = data["task_sensitivity"]
    assert set(effects) == {"HumanEval", "Mbpp"}
    for family, metrics in effects.items():
        assert set(metrics) == set(report.order.METRICS)
        for key, summary in metrics.items():
            assert sum(summary["directions"].values()) == 12
            assert summary["mean_delta_pp"] == data["datasets"][family]["metrics"][key]["mean_delta_pp"]
    mbpp = effects["Mbpp"]["extracted"]
    assert mbpp["rates_pct"] == (
        {"default": 50.0, "collection": 62.5} if revised else {"default": 70.83, "collection": 75.0}
    )
    assert mbpp["directions"]["won_twice"] == (2 if revised else 0)
    assert mbpp["directions"]["lost_once"] == int(revised)
    assert mbpp["leave_one_task_out_pp"] == ([4.55, 18.18] if revised else [0.0, 4.55])
    assert effects["HumanEval"]["extracted"]["leave_one_task_out_pp"] == ([0.0, 9.09] if revised else [0.0, 0.0])
    if revised:
        assert effects["Mbpp"]["extracted_base"]["leave_one_task_out_pp"] == [-9.09, -4.55]
    original = report.REVISED_RESULTS if revised else report.RESULTS
    for name in ("review.json", "measurements.csv"):
        (tmp_path / name).write_bytes((original / name).read_bytes())
    monkeypatch.setattr(report, "REVISED_RESULTS" if revised else "RESULTS", tmp_path)
    chart = tmp_path / "comparison.svg"
    chart.write_bytes(b"old")
    assert report.main([*selection, "--check"]) == 1
    assert chart.read_bytes() == b"old"
    assert report.main(selection) == 0
    assert (b"Revised Python guide" in chart.read_bytes()) is revised
    assert chart.read_bytes() == (original / "comparison.svg").read_bytes()
    (tmp_path / "measurements.csv").write_bytes(first_wins())
    assert report.main(selection) == 1
    assert chart.read_bytes() == (original / "comparison.svg").read_bytes()


@pytest.mark.parametrize(
    "key",
    (
        "controller_sha256",
        "study_sha256",
        "summary_sha256",
        "datasets_sha256",
        "comparison.svg",
        "receipt_indexes",
        "grades_sha256",
        "confirmation_tasks",
        "model_invocations",
        "isolation",
    ),
)
def test_invalid_review(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    review = json.loads((report.RESULTS / "review.json").read_bytes())
    target = review["artifacts"] if key == "comparison.svg" else review
    target[key] = "0" * 64
    (tmp_path / "review.json").write_text(json.dumps(review), encoding="utf-8")
    (tmp_path / "measurements.csv").write_bytes((report.RESULTS / "measurements.csv").read_bytes())
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    assert report.main([]) == 1
    assert not (tmp_path / "comparison.svg").exists()


@pytest.mark.parametrize("revised", [False, True])
def test_prior_and_revised_observations_cannot_be_exchanged(
    revised: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = report.RESULTS if revised else report.REVISED_RESULTS
    for name in ("review.json", "measurements.csv"):
        (tmp_path / name).write_bytes((other / name).read_bytes())
    monkeypatch.setattr(report, "REVISED_RESULTS" if revised else "RESULTS", tmp_path)
    assert report.main(["--revised"] if revised else []) == 1
    assert not (tmp_path / "comparison.svg").exists()


@pytest.mark.parametrize("field", ["inputs", "order", "manifest", "guide", "plan", "previous", "source", "block_plans"])
def test_revised_controller_binding_rejects_consistently_rehashed_changes(field: str, tmp_path: Path) -> None:
    controller = json.loads(report.REVISED_STUDY.read_bytes())
    review = json.loads((report.REVISED_RESULTS / "review.json").read_bytes())
    selected = controller["block_plans"] if field == "block_plans" else controller["digest_bindings"]
    selected["06" if field == "block_plans" else field] = "0" * 64
    source = tmp_path / "controller.json"
    source.write_bytes(report.encode(controller))
    review["controller_sha256"] = report.sha256(source.read_bytes())
    with pytest.raises(ValueError):
        report.verify_study(source, review, revised=True)


def test_cache_bucket_order_survives_json_round_trip() -> None:
    native = {
        "blocks": {
            block: {"cached_tokens_histogram": {arm: {0: 1, 200: 5, 1000: 2} for arm in report.ARMS}}
            for block in report.order.BLOCKS
        }
    }
    encoded = report.encode(native)
    decoded = json.loads(encoded)
    assert report.encode(decoded) != encoded
    assert report.encode(report.native_isolation(decoded)) == encoded
    assert decoded == json.loads(encoded)


@pytest.mark.parametrize("buckets", [{"01": 8}, {"-1": 8}, {"1": 7}, {"0": True, "2": 7}, {"0": 0, "2": 8}])
def test_bad_cache_buckets_fail_closed(buckets) -> None:
    record = json.loads((report.REVISED_RESULTS / "review.json").read_bytes())["isolation"]
    record["blocks"]["04"]["cached_tokens_histogram"]["default"] = buckets
    with pytest.raises(ValueError):
        report.native_isolation(record)


def test_screened_replay_is_a_separate_sample(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        report.build_parser().parse_args(["--revised", "--screened"])
    assert report.main(["--screened", "--check", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["study_sha256"] == "6494f90376fd96d1681758e16a676712b04ebcb5a563c07e2ee3bf06923608f1"
    assert (data["development_tasks"], data["confirmation_tasks"], data["model_invocations"]) == (24, 0, 102)
    assert data["task_sensitivity"]["Mbpp"]["extracted_base"]["directions"]["lost_twice"] == 1
    assert data["task_sensitivity"]["HumanEval"]["extracted"]["leave_one_task_out_pp"] == [0.0, 4.55]
    for family, expected in {"HumanEval": [95.83, 100.0], "Mbpp": [83.33, 83.33]}.items():
        effect = data["task_sensitivity"][family]["extracted"]
        assert [effect["rates_pct"][arm] for arm in ("default", "collection")] == expected
        assert sum(effect["directions"].values()) == 12
        assert effect["mean_delta_pp"] == data["datasets"][family]["metrics"]["extracted"]["mean_delta_pp"]


@pytest.mark.parametrize("filename", ["evidence.json", "comparison.svg", "measurements.csv"])
def test_screened_replay_rejects_a_mixed_study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, filename: str) -> None:
    for name in ("evidence.json", "comparison.svg", "measurements.csv"):
        origin = report.REVISED_RESULTS if name == filename else report.SCREENED_RESULTS
        source = "review.json" if name == filename == "evidence.json" else name
        (tmp_path / name).write_bytes((origin / source).read_bytes())
    monkeypatch.setattr(report, "SCREENED_RESULTS", tmp_path)
    assert report.main(["--screened", "--check"]) == 1
