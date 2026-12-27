"""Qualify and replay a single blind SWE-bench Multilingual development pair. No inference."""

from __future__ import annotations

import argparse
import tarfile
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import Any

import audit_muse_isolation as audit
import qualify_swebench_multilingual as publisher
from _muse_pair import ARMS, bound_records, completion, encode, options, pinned, read_model, save, sha256
from _native_benchmark_runtime import DockerClient, write_json
from _swebench_controls import controls, export_sources, submission
from _swebench_editor import BEGIN, DIVIDER, END, InvalidEdit, prompt, render, select, sources
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

TASK = "briannesbitt__carbon-3005"
BASE = "640940f4a9303e458fc29341821395460f32b3b5"
ARCHIVE = "fb3d238cf9bdc765127aa77f87dae5b763ecc122312571eceb5ee763f818da15"
ISSUE = "6fac749d27c5c91adde69b6c75c06bb54602ecb96b238c29b8b79f9f2f5e6485"
TASK_TEXT = "bc05ebb937dbaa68583a98a4c3c0321f7cbc6b944f7fbaf18a3f7c0e3ee2d5d1"
GUIDE = publisher.ROOT / "benchmarks/agent-effectiveness/development/muse-repair-v1/coordinated-change/SKILL.md"
GUIDE_SHA256 = "c702afda692124acfe274c2c1d0fa1b07517f69aa931294e9f8043e75cc0bdf2"
PLAN_SHA256 = "86eafa740d320d0b246cce9ddff5814f1885d347bb87bf37667cd491b84da9b8"


def issue_text(dataset: Path) -> str:
    return project_issue(dataset, TASK, BASE, ISSUE)


def project_issue(dataset: Path, task: str, base: str, digest_issue: str) -> str:
    """The solver-side projection never selects the reference, hints, grading script or tests."""
    table = import_module("pyarrow.parquet")
    buffer = import_module("pyarrow").BufferReader
    digest = strict_json((publisher.SUITE / "result.json").read_bytes())["parquet_sha256"]
    (row,) = table.read_table(
        buffer(pinned(dataset, digest)),
        columns=["instance_id", "base_commit", "problem_statement"],
        filters=[("instance_id", "=", task)],
        use_threads=False,
    ).to_pylist()
    issue = row["problem_statement"]
    if row["instance_id"] != task or row["base_commit"] != base or sha256(issue.encode()) != digest_issue:
        raise ValueError("Unexpected issue")
    return issue


def campaign(model: str, task: str, guide: bytes) -> tuple[dict[str, Any], list[bytes]]:
    """One user message per arm. The unguided request is always sent first for this single pair."""
    if sha256(task.encode()) != TASK_TEXT or sha256(guide) != GUIDE_SHA256 or guide.decode() in task:
        raise ValueError("Unreviewed prompt")
    settings = options(model)
    schedule = []
    requests = []
    for position, (arm, content) in enumerate(zip(ARMS, (task, guide.decode() + "\n\n" + task), strict=True), 1):
        raw = encode({**settings, "messages": [{"role": "user", "content": content}]})
        schedule.append({"condition": arm, "position": position, "request_sha256": sha256(raw)})
        requests.append(raw)
    return {
        "schema_version": 1,
        "scope": "public_development",
        "task": TASK,
        "base_commit": BASE,
        "archive_sha256": ARCHIVE,
        "issue_sha256": ISSUE,
        "task_text_sha256": TASK_TEXT,
        "guide_sha256": GUIDE_SHA256,
        "options": settings,
        "available_tools": [],
        "schedule": schedule,
        "primary": "publisher_resolved",
        "attempts_per_arm": 1,
    }, requests


def unchanged_edit(files: dict[str, str], excerpts: dict[str, list[str]]) -> bytes:
    """Insert a blank line before a declaration in each of two visible files."""
    changes = []
    for path, parts in sorted(excerpts.items()):
        candidates = (
            line
            for part in parts
            for line in part.splitlines(keepends=True)
            if line.lstrip().startswith(("public function ", "protected function ", "private function "))
            and files[path].count(line) == 1
        )
        line = next(candidates, None)
        if line:
            changes.append(f"{path}\n{BEGIN}{line}{DIVIDER}\n{line}{END}")
        if len(changes) == 2:
            return "".join(changes).encode()
    raise ValueError("Insufficient independent editor controls")


def collect(
    directory: Path, responses: Path, plan: dict[str, Any], requests: list[bytes]
) -> tuple[list[bytes], dict[str, Any]]:
    """Bind the complete serial trial and its independent readiness check before evaluating either answer."""
    plan_hash = sha256(encode(plan))
    if plan_hash != PLAN_SHA256 or [sha256(body) for body in requests] != [
        s["request_sha256"] for s in plan["schedule"]
    ]:
        raise ValueError("Unbound requests")
    answers, report = serial(directory, responses, plan, len(requests), lambda i, _: requests[i])
    report["usage"] = dict(zip(ARMS, report["usage"], strict=True))
    return answers, report


def serial(
    directory: Path,
    responses: Path,
    plan: dict[str, Any],
    count: int,
    request: Callable[[int, list[bytes]], bytes],
) -> tuple[list[bytes], dict[str, Any]]:
    """Reconstruct each request using only previously verified answers, in order."""
    plan_hash = sha256(encode(plan))
    pinned(directory / "plan.json", plan_hash)
    control, start = audit.readiness(plan["options"], plan_hash, responses)
    records = [start]
    identities = {audit.identifier(control["id"])}
    revision = audit.identifier(start["profile_revision"])
    answers: list[bytes] = []
    usage = []
    requests = (request(i, answers) for i in range(count))
    for _, raw, meta in bound_records(directory, responses, plan, requests):
        response = strict_json(raw)
        identifier = audit.identifier(response["id"])
        if identifier in identities or meta["profile_revision"] != revision:
            raise ValueError("Unexpected response identity")
        identities.add(identifier)
        records.append(meta)
        text, info = completion(raw)
        answers.append(text)
        usage.append(
            {
                "cached_tokens": audit.cached(response),
                "prompt_tokens": info["prompt_tokens"],
                "generated_tokens": info["generated_tokens"],
                "truncated": info["finish_reason"] == "length",
            }
        )
    digest = audit.verify_run(responses, records)
    return answers, {
        "records_sha256": digest,
        "server_reset_verified": False,
        "readiness_cached_tokens": audit.cached(control),
        "usage": usage,
    }


def audit_files(directory: Path, responses: Path) -> dict[str, Any]:
    """Audit the original serial run without a Docker runtime, grader or access to the solutions."""
    plan = strict_json(pinned(directory / "plan.json", PLAN_SHA256))
    requests = [pinned(directory / f"{s['position']:03}.request.json", s["request_sha256"]) for s in plan["schedule"]]
    return collect(directory, responses, plan, requests)[1]


def trial(
    client: DockerClient,
    spec: Any,
    pins: dict[str, Any],
    reply: bytes,
    files: dict[str, str],
    excerpts: dict[str, list[str]],
    name: str,
) -> dict[str, Any]:
    try:
        diff, changed = render(reply, files, excerpts)
    except InvalidEdit as error:
        return {"submitted": False, "reason": str(error), "native": None}
    prediction = {"instance_id": spec.instance_id, "model_name_or_path": name, "model_patch": diff.decode()}
    (client.output / "prediction.jsonl").write_bytes(encode(prediction) + b"\n")
    log = submission(client, pins["base_commit"], spec.eval_script.encode(), diff, changed)
    result, _ = publisher.summarize_log(
        spec, log, diff.decode(), pins, import_module("swebench.harness.grading"), name=name
    )
    write_json(
        client.output / "submission.json",
        {
            "log_sha256": sha256(log.read_bytes()),
            "files": {p: sha256(data) for p, data in changed.items()},
            "observed": result,
        },
    )
    return {"submitted": True, "patch_sha256": sha256(diff), "edited_files": len(changed), "native": result}


def environment(output: Path, declaration: Path, case: dict[str, Any]) -> Callable[[str], DockerClient]:
    folder = checked_path(output)
    if folder.exists() or not folder.is_relative_to(publisher.ROOT / ".venv"):
        raise ValueError("Expected a fresh private output directory")
    pins = case["inputs"]
    runtime = strict_json(declaration.read_bytes())
    if (
        case["observed"]["holds"]
        or runtime["schema_version"] != 1
        or runtime["image_reference"] != "docker.io/" + pins["image"]
    ):
        raise ValueError("Unqualified environment")
    folder.mkdir(parents=True)
    write_json(folder / "runtime.json", runtime)

    def engine(label: str) -> DockerClient:
        return DockerClient(publisher.ROOT, folder / label, folder / "runtime.json")

    return engine


def recheck(
    engine: Callable[[str], DockerClient],
    dataset: Path,
    task: str,
    case: dict[str, Any],
    files: dict[str, str],
    excerpts: dict[str, list[str]],
) -> tuple[Any, dict[str, Any]]:
    pins = case["inputs"]
    spec, reference = publisher.load_task(dataset, task, pins)
    logs = controls(engine("publisher"), pins["base_commit"], spec.eval_script.encode(), reference.encode())
    observed = publisher.compare_controls(spec, logs, reference, pins)
    if publisher.fingerprint(observed) != publisher.fingerprint(case["observed"]):
        raise ValueError("Environment drift")
    control = trial(engine("editor"), spec, pins, unchanged_edit(files, excerpts), files, excerpts, "control")
    if control["native"] != observed["unchanged"] or control["edited_files"] != 2:
        raise ValueError("Editor control changed the outcome")
    return spec, {"publisher": observed, "editor": control}


def execute(args: argparse.Namespace) -> dict[str, Any]:
    """Rebuild the blinded inputs independently and replay controls on each invocation."""
    if args.operation == "audit":
        return audit_files(args.directory, args.responses)
    case = strict_json(publisher.REPORT.read_bytes())["cases"][TASK]
    pins = case["inputs"]
    if pins["base_commit"] != BASE:
        raise ValueError("Unexpected base")
    folder = checked_path(args.output)
    engine = environment(folder, args.runtime, case)
    source = export_sources(engine("base"), BASE)
    files = sources(source, ARCHIVE)
    issue = issue_text(args.parquet)
    excerpts = select(issue, files)
    plan, requests = campaign(read_model(args.model_file), prompt(issue, excerpts), pinned(GUIDE, GUIDE_SHA256))
    plan_hash = sha256(encode(plan))
    if plan_hash != PLAN_SHA256:
        raise ValueError("Unknown plan")
    result: dict[str, Any] = {
        "task": TASK,
        "scope": plan["scope"],
        "plan_sha256": plan_hash,
        "source_files": len(files),
        "shown_files": len(excerpts),
        "excerpts": sum(map(len, excerpts.values())),
    }
    if args.operation == "grade":
        replies, isolation = collect(args.directory, args.responses, plan, requests)
        if isolation["records_sha256"] != args.records_sha256:
            raise ValueError("Unreviewed record set")
        result["isolation"] = isolation

    spec, result["controls"] = recheck(engine, args.parquet, TASK, case, files, excerpts)
    if args.operation == "freeze":
        save(plan, requests, args.directory)
    else:
        results = {}
        for arm, reply in zip(ARMS, replies, strict=True):
            results[arm] = trial(engine(arm), spec, pins, reply, files, excerpts, "Muse")
            write_json(folder / f"{arm}.json", results[arm])
        result["results"] = results
    write_json(folder / "result.json", result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    operations = parser.add_subparsers(dest="operation", required=True)
    freeze = operations.add_parser("freeze")
    operations.add_parser("audit").add_argument("--responses", type=Path, required=True)
    grade = operations.add_parser("grade")
    for sub in (freeze, grade):
        for name in ("parquet", "runtime", "model-file", "output"):
            sub.add_argument("--" + name, type=Path, required=True)
    grade.add_argument("--responses", type=Path, required=True)
    grade.add_argument("--records-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok": false}' if args.json else "Unqualified or incomplete repair trial.")
        return 1
    print(encode({"ok": True, **result}).decode() if args.json else "Verified. Use --json for the receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
