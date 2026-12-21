"""Exercise the token-claim validator with synthetic records, without scoring agents."""

from pathlib import Path
import json, runpy, sys, tempfile

sys.path.insert(0, str(Path("tools").resolve()))
sys.path.insert(0, str(Path("tests").resolve()))
suite = runpy.run_path("tests/test_benchmark_artifacts.py")
catalog = json.loads(Path("data/skills_catalog.json").read_bytes())
scenarios = json.loads(Path("data/benchmark_scenarios.json").read_bytes())
totals = dict(complete_controls=0, rejected_omissions=0, rejected_substitutions=0)
with tempfile.TemporaryDirectory() as name:
    root = Path(name)
    artifact = suite["_token_record"](root)
    for scenario in scenarios:
        if scenario["dataset_track_id"] == "source-skill-repository":
            continue
        entry = next(e for e in catalog if scenario["id"] in e["benchmark_scenarios"])
        artifact.update(
            skill_id=entry["id"],
            scenario_id=scenario["id"],
            source_commit=entry["commit_sha"],
            source_repo=entry["source_repo"],
            source_path=entry["source_path"],
        )
        artifact["input_snapshot"]["identifier"] = entry["immutable_source_url"]
        artifact["evidence"]["citations_or_paths"] = [entry["source_path"]]
        names = scenario["objective_checks"]

        def check(ids):
            artifact["objective_checks"] = ids
            artifact["evidence"]["context_memory"]["quality_deltas_by_check"] = dict.fromkeys(ids, 0)
            return suite["_check_record"](root, artifact)

        result = check(names)
        assert result["verdict"] == "artifact_complete", result
        totals["complete_controls"] += 1
        for omitted in names:
            remaining = [key for key in names if key != omitted]
            for label, ids in (
                ("rejected_omissions", remaining),
                ("rejected_substitutions", remaining + ["replacement"]),
            ):
                result = check(ids)
                assert result["verdict"] == "artifact_incomplete" and any(
                    omitted in error for error in result["errors"]
                ), result
                totals[label] += 1
print(json.dumps(totals))
