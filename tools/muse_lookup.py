"""Freeze and verify a single installed recommendation before source lookup. No model transport."""

from __future__ import annotations

import argparse
import re
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import _installed_search as search
import audit_muse_installed as checks
import muse_installed as study
import muse_repair as repair
import package_skills
import qualify_swebench_multilingual as publisher
from _lib_b.frontmatter_utils import parse
from _muse_installed import Guide, Repair
from _muse_pair import ARMS, encode, pinned, read_model, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import export_sources
from _swebench_editor import select
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from report_muse_installed import PLANS as PREVIOUS

PROTOCOL = study.PROTOCOL.parent.parent / "muse-lookup/plans.json"
ACTIONS = ("read-code", "search-code")
MODULES = (
    "muse_lookup",
    "audit_muse_installed",
    "_installed_search",
    "_package_ranking",
    "_native_benchmark_runtime",
    "_trial_transcript",
    "_lib_b/frontmatter_utils",
)


@dataclass(frozen=True)
class Library:
    root: Path
    digest: str
    manifest: dict[str, Any]

    @classmethod
    def verify(cls, package: Path, installed: Path, digest: str) -> Library:
        info = package_skills.verify(package, installed=installed, rebuild_from=publisher.ROOT)
        manifest = strict_json(pinned(installed / package_skills.MANIFEST, digest))
        if (
            info.get("variant") != "maintained"
            or not info.get("library")
            or info.get("inline")
            or manifest["collection_commit"] != info["collection_commit"]
        ):
            raise ValueError("Expected the frozen maintained library")
        # Never import code from an input archive. Run the byte-identical checkout implementation.
        for entry, module in (("__main__", "_installed_search"), ("_package_ranking", "_package_ranking")):
            path = f"library/find/{entry}.py"
            if (
                pinned(installed / path, manifest["files"][path]["sha256"])
                != Path(__file__).with_name(module + ".py").read_bytes()
            ):
                raise ValueError("Different search implementation")
        return cls(installed, digest, manifest)

    def recommend(self, issue: str) -> tuple[dict[str, Guide], dict[str, Any]]:
        """Only the public issue and available operations can influence ranking."""
        pinned(self.root / package_skills.MANIFEST, self.digest)
        result = search.search(self.root, issue, exact=False, limit=1, details=True, can=ACTIONS)
        pinned(self.root / package_skills.MANIFEST, self.digest)
        route = {
            "stage": "navigate",
            "actions": list(ACTIONS),
            "lookup_sha256": sha256(encode(result)),
            "availability": result["availability"],
            "procedures": [],
        }
        if not result["matches"]:
            return {}, route
        (match,) = result["matches"]
        row = search.entries(self.manifest)[match["id"]]
        entry, body = row["entrypoint"], row["maintained_entrypoint"]
        wrapper = pinned(self.root / entry, self.manifest["files"][entry]["sha256"]).decode()
        source = pinned(self.root / body, self.manifest["files"][body]["sha256"]).decode()
        meta, _ = parse(wrapper)
        name = meta["name"]
        if (
            meta.get("disable-model-invocation")
            or meta["metadata"]["source_skill_id"] != match["id"]
            or entry != match["entrypoint"]
            or entry != f"library/skills/{name}/SKILL.md"
            or f"[maintained instructions](../../../{body})" not in wrapper
            or not match["procedures"]
        ):
            raise ValueError("Unbound library result")
        route["procedures"] = match["procedures"]
        return {name: Guide(name, meta["description"], wrapper, source)}, route


class Lookup(Repair):
    """The guide is visible only while the agent can still choose source lookups."""

    def selected(self, arm: str) -> Guide | None:
        if arm not in ARMS or len(self.menu) > 1:
            raise ValueError("Unexpected routing decision")
        return next(iter(self.menu.values()), None) if arm == "collection" else None

    def preview(self, arm: str) -> str:
        guide = self.selected(arm)
        return (guide.delivery() if guide else "") + super().preview("default")

    def context(self, arm: str, lookup: bytes) -> tuple[str, dict[str, list[str]], dict[str, Any]]:
        # Apply the same parser to both arms. No reply can request a second delivery.
        _, shown, info = super().context("default", lookup)
        guide = self.selected(arm)
        if arm == "collection":
            info.update(selection="delivered" if guide else "no_match", delivered=guide.record() if guide else None)
        return "", shown, info


def build(
    key: str, case: dict[str, Any], first: str, library: Library, parquet: Path, archive: Path, model: str
) -> study.Study:
    base = study.build(key, case, first, {}, library.digest, parquet, archive, model)
    plan = base.plan
    menu, plan["route"] = library.recommend(base.task.issue)
    task = Lookup(base.task.issue, base.task.files, menu, base.task.options)
    plan["offers"] = [guide.record() for guide in menu.values()]
    plan["sources"].update({name: sha256((Path(__file__).parent / (name + ".py")).read_bytes()) for name in MODULES})
    for slot in plan["schedule"]:
        if slot["stage"] == "navigate":
            slot["request_sha256"] = sha256(task.request(slot["condition"], []))
    return study.Study(plan, task)


def cohort(digest: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    old, assignments, cases = study.cohort(PREVIOUS)
    protocol = strict_json(pinned(PROTOCOL, digest))
    plans = protocol["plans"]
    if (
        protocol["schema_version"] != 1
        or protocol["replay_of"] != PREVIOUS
        or list(plans) != list(old["plans"])
        or len(set(plans.values())) != len(plans)
        or any(not re.fullmatch("[0-9a-f]{64}", s) for s in (protocol["package_manifest_sha256"], *plans.values()))
    ):
        raise ValueError("Changed development cohort")
    return protocol, assignments, cases


def check_delivery(trial: study.Study, texts: list[str], answers: list[bytes]) -> None:
    """Compare every captured message to the unassisted controller with that arm's own earlier answers."""
    task = trial.task
    baseline = Repair(task.issue, task.files, {}, task.options)
    for i, (slot, text) in enumerate(zip(trial.plan["schedule"], texts, strict=True)):
        own = answers[i - i % len(study.STAGES) : i]
        plain = strict_json(baseline.request("default", own))["messages"][0]["content"]
        expected = ""
        for guide in task.menu.values():
            if any(part in plain for part in (guide.wrapper, guide.body, guide.description)):
                raise ValueError("Guide in unassisted context")
            if slot["condition"] == "collection" and slot["stage"] == "navigate":
                expected = guide.delivery()
        if text != expected + plain:
            raise ValueError("Unexpected procedure delivery")


def execute(args: argparse.Namespace) -> dict[str, Any]:
    protocol, assignments, cases = cohort(args.manifest_sha256)
    plans = protocol["plans"]
    library = Library.verify(args.package, args.installed, protocol["package_manifest_sha256"])
    model = read_model(args.model_file)

    def trial_for(key: str, archive: Path) -> study.Study:
        trial = build(key, cases[key], assignments[key]["first"], library, args.parquet, archive, model)
        if sha256(encode(trial.plan)) != plans[key]:
            raise ValueError("Unreviewed lookup plan")
        return trial

    if args.operation == "audit":
        runs = []
        receipts = {}
        for key, digest in plans.items():
            run = checked_path(args.sessions / key)
            trial = trial_for(key, args.controls / key / "base/sources.tar.gz")
            answers, texts, report = checks.replay(run, trial, digest)
            check_delivery(trial, texts, answers)
            receipts[key] = report
            runs.append((run, len(texts), report["records_sha256"]))
        return {**checks.verify_sequence(runs), "issues_checked": receipts}

    key = args.task
    run = checked_path(args.sessions / key)
    output = args.controls / key
    case = cases[key]
    result: dict[str, Any] = {"task": key, "scope": "exposed_development_replay", "plan_sha256": plans[key]}
    if args.operation == "advance":
        trial = trial_for(key, output / "base/sources.tar.gz")
        return {**result, **trial.advance(run, args.position)}

    if args.operation == "freeze":
        if run.exists():
            raise ValueError("Expected new run")
    else:
        output = args.output
    engine = repair.environment(output, args.runtime, case)
    archive = export_sources(engine("base"), case["inputs"]["base_commit"])
    trial = trial_for(key, archive)
    task = trial.task
    if args.operation == "grade":
        answers, texts, audit = checks.replay(run, trial, plans[key])
        check_delivery(trial, texts, answers)
        if audit["records_sha256"] != args.records_sha256:
            raise ValueError("Unreviewed records")
        result["isolation"] = audit
    shown = select(task.issue, task.files)
    spec, result["controls"] = repair.recheck(engine, args.parquet, key, case, task.files, shown)
    if args.operation == "freeze":
        trial.save(run / "paired")
    else:
        results = {}
        for i in range(0, len(answers), len(study.STAGES)):
            arm = trial.plan["schedule"][i]["condition"]
            reply, excerpts, info = task.submission(arm, answers[i : i + len(study.STAGES)])
            outcome = repair.trial(engine(arm), spec, case["inputs"], reply, task.files, excerpts, "Muse")
            results[arm] = {**info, **outcome}
            write_json(output / f"{arm}.json", results[arm])
        result["results"] = results
    write_json(output / "result.json", result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    for name in ("sessions", "controls", "model-file", "package", "installed", "parquet"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--json", action="store_true")
    ops = parser.add_subparsers(dest="operation", required=True)
    ops.add_parser("audit")
    for name in ("freeze", "advance", "grade"):
        sub = ops.add_parser(name)
        sub.add_argument("--task", choices=publisher.TRANSFER_CASES, required=True)
        if name == "advance":
            sub.add_argument("--position", type=int, choices=(2, 3, 5, 6), required=True)
        else:
            sub.add_argument("--runtime", type=Path, required=True)
        if name == "grade":
            sub.add_argument("--output", type=Path, required=True)
            sub.add_argument("--records-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Unqualified or incomplete source lookup trial.")
        return 1
    print(encode({"ok": True, **result}).decode() if args.json else "Verified. Use --json for the receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
