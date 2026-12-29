"""Reproduce the screened development assignment, installed delivery and request schedule offline.

Run from the pre-allocation checkout named below. This script never submits or grades answers.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "072f980dc55ee73f9add5d7af3014a2d50690658"
HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parents[3] / "benchmarks/agent-effectiveness/development/muse-python-screened"
ALLOCATION = "926bf207033af25deed1142ee0e40a6f4f16854e4c232908d30fa60de719bbe7"
PREVIOUS = "47b426503f88fd7492451009c2037f38fba0981f0585ee59f56f6990e66be7f4"
STUDY = "6494f90376fd96d1681758e16a676712b04ebcb5a563c07e2ee3bf06923608f1"


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def main() -> None:
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    check(revision == SOURCE and Path("tools").is_dir(), "Use the pre-allocation repository root")
    check(not subprocess.check_output(["git", "status", "--porcelain"]), "Use a clean checkout")
    sys.path.insert(0, str(Path("tools").resolve()))

    import _evalplus_pilot as evaluator
    import _publisher_evalplus as grader
    import draw_muse_sample as sampling
    import muse_evalplus as coding
    import muse_evalplus_order as order
    import package_skills
    import report_muse_population as audit
    from _confirmation import publisher_digest
    from _muse_installed import guides
    from _muse_pair import encode, pinned, read_model, sha256
    from _muse_windows import Block, manifest

    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    audit.add_publisher_inputs(parser)
    parser.add_argument("--model-file", type=Path, help="Local model ID for offline request verification")
    args = parser.parse_args()
    allocation = json.loads(pinned(PROTOCOL / "allocation.json", ALLOCATION))
    check(allocation["source"] == SOURCE, "Source drift")
    frame, pools = sampling.sampling_frame(audit.population(args), [])
    check(frame == allocation["frame"], "Screening drift")
    groups = []
    for name in evaluator.DATASETS:
        family = name.removesuffix("Plus.jsonl.gz").lower()
        pool = pools[family]
        rows = evaluator.publisher_rows(args.evalplus, name)
        selected = evaluator.select([row for row in rows if publisher_digest(family, row["task_id"]) in pool])
        observed = [(row["task_id"], sha256(row["prompt"].encode())) for row in selected]
        check(observed == list(allocation["assignments"][family].items()), "Assignment drift")
        check(all(pool[publisher_digest(family, key)] == digest for key, digest in observed), "Prompt drift")
        groups.append(selected)
    tasks = {row["task_id"]: row for pair in zip(*groups, strict=True) for row in pair}
    check(len(tasks) == 24 and grader.grader_sha256() == allocation["grader_sha256"], "Grader or cohort drift")
    with tempfile.TemporaryDirectory() as tmp:
        package, installed = Path(tmp) / "python.zip", Path(tmp) / "installed"
        package_skills.assemble(coding.ROOT, SOURCE, [coding.SKILL], package, maintained=True)
        package_skills.extract(package, installed)
        (guide,) = guides(package, installed, coding.ROOT, allocation["manifest_sha256"]).values()
        delivery = guide.delivery().encode()
    check(sha256(delivery) == allocation["delivery_sha256"], "Delivery drift")
    print("Verified 24 assignments, source fingerprints, grader code and installed guide")
    if args.model_file is None:
        print("Request schedule unchecked without --model-file")
        return

    plan, requests = coding.campaign(tasks, SOURCE, delivery, read_model(args.model_file))
    check(sha256(encode(plan["schedule"])) == allocation["requests_sha256"], "Schedule drift")
    plan.update(
        scope=coding.TRANSFER_SCOPE,
        manifest_sha256=allocation["manifest_sha256"],
        evaluator_memory_bytes=coding.TRANSFER_MEMORY_BYTES,
    )
    layout = json.loads(pinned(order.REHEARSAL, order.REHEARSAL_SHA256))["rehearsal"]
    blocks: dict[str, Block] = {}
    for key, positions in zip(order.BLOCKS, layout["blocks"], strict=True):
        slots = [dict(plan["schedule"][n - 1], position=i) for i, n in enumerate(positions, 1)]
        block = dict(
            plan,
            experiment="python_screened_development",
            block=key,
            protocol_sha256=sha256((PROTOCOL / "README.md").read_bytes()),
            allocation_sha256=ALLOCATION,
            source_plan_sha256=sha256(encode(plan)),
            previous_records_sha256=PREVIOUS,
            schedule=slots,
        )
        blocks[key] = block, [requests[n - 1] for n in positions]
    check(sha256(encode(manifest(blocks))) == STUDY, "Study drift")
    print("Verified 96 planned requests in six blocks")


if __name__ == "__main__":
    main()
