"""Check the original paired draw in a clean pre-allocation checkout, without model or grader calls."""

import argparse
import subprocess
import sys
from pathlib import Path

SOURCE = "2b627e8c5dd5bf5fdfe7f7fdffc59c424e45d829"
DIGEST = "dc679f917fb8beaa5aa22521885a793571f5d35f234c7410571854ef9c61d332"
ALLOCATION = (
    Path(__file__).resolve().parents[4]
    / "benchmarks/agent-effectiveness/development/muse-python-procedure/allocation.json"
)


def main() -> None:
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if revision != SOURCE or not Path("tools").is_dir() or subprocess.check_output(["git", "status", "--porcelain"]):
        raise ValueError("Run from the clean pre-allocation root")
    sys.path.insert(0, str(Path("tools").resolve()))

    import _evalplus_pilot as evaluator
    import _publisher_evalplus as grader
    import draw_muse_sample as sampling
    import report_muse_population as audit
    from _confirmation import publisher_digest
    from _muse_pair import encode, pinned, sha256
    from _trial_transcript import strict_json

    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    audit.add_publisher_inputs(parser)
    args = parser.parse_args()
    allocation = strict_json(pinned(ALLOCATION, DIGEST))
    frame, pools = sampling.sampling_frame(audit.population(args), [])
    if allocation["source"] != SOURCE or frame != allocation["frame"]:
        raise ValueError("Different source or eligibility screen")
    if grader.grader_sha256() != allocation["grader_sha256"]:
        raise ValueError("Different grader")
    for filename in evaluator.DATASETS:
        family = filename.removesuffix("Plus.jsonl.gz").lower()
        pool = pools[family]
        eligible = {}
        for row in evaluator.publisher_rows(args.evalplus, filename):
            key, text = row["task_id"], row["prompt"]
            digest = publisher_digest(family, key)
            if digest in pool and evaluator.SEQUENCES.search(text):
                if sha256(text.encode()) != pool[digest] or key in eligible:
                    raise ValueError("Unexpected publisher row")
                eligible[key] = text.encode()
        if len(eligible) != allocation["sequence_candidates"][family]:
            raise ValueError("Different eligible population")
        ranked = sorted(eligible, key=lambda key: sha256(("python-sequences-v1/" + key).encode()))
        sample = sorted(ranked[:24], key=lambda key: (len(eligible[key]), key))
        ordered = []
        for i in range(0, 24, 2):
            pair = sample[i : i + 2]
            digest = sha256(encode([SOURCE, family, *pair]))
            ordered.extend(pair if int(digest[-1], 16) % 2 == 0 else reversed(pair))
        observed = [(key, sha256(eligible[key])) for key in ordered]
        if len(observed) != 24 or observed != list(allocation["assignments"][family].items()):
            raise ValueError("Unexpected matched allocation")
    print("Verified 48 assignments across two datasets. No inference or grading.")


if __name__ == "__main__":
    main()
