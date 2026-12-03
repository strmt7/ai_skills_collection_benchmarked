"""Exercise matched trial reports with a local, simulated result replacement."""

import argparse
import hashlib
import importlib.util
import json
import runpy
import tempfile
from pathlib import Path
from unittest.mock import patch

from _lib_b.io_utils import dumps_deterministic


def load_module(path):
    spec = importlib.util.spec_from_file_location("matched_report_reader", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def control(reader, root):
    fixture = runpy.run_path("tests/test_summarize_agent_trials.py")["matched"].__wrapped__
    protocol, trials = fixture(root)
    accepted = reader.summarize(protocol, trials)
    unaffected = hashlib.sha256(dumps_deterministic(accepted).encode()).hexdigest()
    target = trials / "repetition-1/default/result.json"
    original_digest = reader.sha256(target)
    verify = reader.verify_result

    def replace_one_result(*args, **kwargs):
        verified = verify(*args, **kwargs)
        if args[0] == target.parent:
            record = reader.read_json(target)
            record["elapsed_seconds"] = 2.5
            replacement = target.with_name("replacement.json")
            replacement.write_text(json.dumps(record), encoding="utf-8")
            replacement.replace(target)
        return verified

    with patch.object(reader, "verify_result", replace_one_result):
        try:
            report = reader.summarize(protocol, trials)
        except ValueError as error:
            assert str(error) == "trial result changed during verification: repetition-1/default/result.json"
            changed = {"accepted": False, "diagnostic": str(error)}
        else:
            row = report["attempts"][0]
            assert row["result_sha256"] != original_digest
            assert row["result_sha256"] == reader.sha256(target)
            assert row["elapsed_seconds_diagnostic_only"] is None
            changed = {
                "accepted": True,
                "reported_elapsed_seconds": row["elapsed_seconds_diagnostic_only"],
                "elapsed_seconds_in_hashed_result": reader.read_json(target)["elapsed_seconds"],
                "digest_matches_modified_result": row["result_sha256"] == reader.sha256(target),
            }
    assert reader.sha256(target) != original_digest and reader.read_json(target)["elapsed_seconds"] == 2.5
    return {"unmodified_trial_summary_sha256": unaffected, "changed_trial_result": changed, "provider_requests": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(control(load_module(args.implementation), Path(work)), indent=2))


if __name__ == "__main__":
    main()
