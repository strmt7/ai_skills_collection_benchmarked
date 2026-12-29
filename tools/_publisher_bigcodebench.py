"""Run BigCodeBench Complete controls and audited responses in separate pinned containers."""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any

import _bigcodebench as source
import _bigcodebench_runtime as native
from _confirmation import publisher_digest
from _muse_pair import ARMS, Pair, compare, completion, encode, paired_status, pinned, sha256
from _muse_windows import Block
from _native_benchmark_runtime import packet_identity
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

FAMILY = "bigcodebench"


def grader_sha256() -> str:
    files = (
        "_publisher_bigcodebench.py",
        "_bigcodebench.py",
        "_bigcodebench_runtime.py",
        "_bigcodebench_worker.py",
        "_evalplus_pilot.py",
        "_native_benchmark_runtime.py",
        "_muse_pair.py",
        "_trial_transcript.py",
    )
    return sha256(encode({name: sha256(Path(__file__).with_name(name).read_bytes()) for name in files}))


def _read(path: Path, columns: list[str], ids: list[str] | None = None) -> list[dict[str, Any]]:
    data = import_module("pyarrow").BufferReader(pinned(path, source.DATASET_SHA256))
    table = import_module("pyarrow.parquet").read_table(
        data,
        columns=["task_id", "complete_prompt", *columns],
        use_threads=False,
        filters=None if ids is None else [("task_id", "in", ids)],
    )
    return table.to_pylist()


def candidates(path: Path) -> dict[str, str]:
    """Apply the development environment's prompt and import restrictions before sampling.

    Do not rank, inspect implementations, or require sequence vocabulary for the wider population.
    """
    rows = _read(path, ["libs"])
    if len(rows) != 1140 or len({r["task_id"] for r in rows}) != len(rows):
        raise ValueError("Unexpected BigCodeBench frame")
    accepted = {}
    for row in rows:
        libraries = ast.literal_eval(row["libs"])
        if (
            isinstance(libraries, list)
            and libraries
            and all(isinstance(lib, str) and lib.split(".")[0] in source.LIBRARIES for lib in libraries)
            and not source.EXCLUDE.search(row["complete_prompt"])
        ):
            key = row["task_id"]
            accepted[publisher_digest(FAMILY, key)] = key
    return accepted


def _tasks(path: Path, draft: dict[str, Any]) -> dict[str, Any]:
    if draft["grader_sha256"] != grader_sha256():
        raise ValueError("Unreviewed BigCodeBench grader")
    accepted = candidates(path)
    ids = [accepted[t["publisher_id_sha256"]] for t in draft["pairs"]]
    rows = _read(path, ["test", "canonical_solution", "entry_point"], ids)
    if not ids or len(rows) != len(ids) or set(ids) != {r["task_id"] for r in rows}:
        raise ValueError("Incomplete BigCodeBench assignment")
    for row in rows:
        native.cases(row)
    return {publisher_digest(FAMILY, r["task_id"]): r for r in rows}


def _wheels(assets: Path) -> dict[str, bytes]:
    """Read once for independent reconstruction of every original transfer."""
    wheels = {}
    for name, digest in strict_json(pinned(native.LOCK, native.LOCK_SHA256)).items():
        with checked_path(assets / name).open("rb") as stream:
            raw = stream.read(64 * 1024**2 + 1)
        if len(raw) > 64 * 1024**2 or sha256(raw) != digest:
            raise ValueError("Unverified BigCodeBench wheel")
        wheels[name] = raw
    return wheels


@dataclass
class Session:
    assets: Path
    root: Path
    windows: dict[str, dict[str, Any]]
    tasks: dict[str, Any]
    wheels: dict[str, bytes]
    seen: set[str]

    def observe(self, path: Path, task: dict[str, Any], solution: bytes, runtime: Path | None) -> tuple[str, str]:
        if runtime is not None:
            native.grade(self.assets, runtime, path, task, solution)
        receipt = native.replay(path, task, solution)
        lease = strict_json(checked_path(path / "lease.json").read_bytes())
        identity = lease["container_id"]
        files = {
            **self.wheels,
            "worker.py": native.WORKER.read_bytes(),
            "module.py": solution,
            "test.json": encode({k: task[k] for k in ("task_id", "entry_point", "test")}),
        }
        ack = strict_json(checked_path(path / "packet/stdout.native").read_bytes())
        if (
            not isinstance(identity, str)
            or not identity
            or identity in self.seen
            or encode(ack) != encode(packet_identity(files))
        ):
            raise ValueError("Reused container or unrelated BigCodeBench inputs")
        self.seen.add(identity)
        return receipt["result"]["status"], sha256(encode([identity, receipt]))

    def windows_for(self, phase: str, selected: list[str] | None) -> list[str]:
        parent = self.root / phase
        if selected is None:
            if {p.name for p in checked_path(parent).iterdir()} != set(self.windows):
                raise ValueError("Incomplete BigCodeBench evidence")
            return list(self.windows)
        if (
            not 1 <= len(selected) <= 8
            or len(set(selected)) != len(selected)
            or any(key not in self.windows or (parent / key).exists() for key in selected)
        ):
            raise ValueError("Expected new BigCodeBench windows")
        return selected

    def controls(self, selected: list[str] | None = None, runtime: Path | None = None) -> dict[str, Any]:
        """Every reference must pass and every empty module must fail. A timeout is inconclusive."""
        if (selected is None) != (runtime is None):
            raise ValueError("Control capture requires explicit windows")
        seals = {}
        total = 0
        for key in self.windows_for("controls", selected):
            folder = checked_path(self.root / "controls" / key)
            plan = self.windows[key]
            records = []
            for slot in plan["schedule"][::2]:
                task = self.tasks[slot["task_id"]]
                reference = (task["complete_prompt"] + "\n" + task["canonical_solution"]).encode()
                for label, code, expected in (("reference", reference, "pass"), ("empty", b"", "fail")):
                    path = folder / f"{slot['pair']:04}" / label
                    status, digest = self.observe(path, task, code, runtime)
                    if status != expected:
                        raise ValueError("BigCodeBench control failed")
                    records.append(digest)
                total += 1
            seals[key] = _seal(folder, plan, records, runtime)
        return dict(controlled_pairs=total, controls_sha256=sha256(encode(seals)))


def _seal(
    folder: Path, plan: dict[str, Any], records: list[str], runtime: Path | None, audit: str | None = None
) -> str:
    raw = encode(dict(plan_sha256=sha256(encode(plan)), records_sha256=audit, observations=records))
    path = folder / "window.json"
    if runtime is not None:
        with path.open("xb") as stream:
            stream.write(raw)
    else:
        pinned(path, sha256(raw))
    return sha256(raw)


def prepare(args: argparse.Namespace, blocks: dict[str, Block], drafts: dict[str, dict[str, Any]]) -> Session:
    root = checked_path(args.bigcodebench_evidence)
    base = native.ROOT / ".venv"
    if not root.is_relative_to(base) or root == base:
        raise ValueError("Keep native evidence in private project storage")
    windows = {key: plan for key, (plan, _) in blocks.items() if plan["benchmark"] == FAMILY}
    tasks = _tasks(args.bigcodebench, drafts[FAMILY])
    return Session(args.bigcodebench_assets, root, windows, tasks, _wheels(args.bigcodebench_assets), set())


def run(
    session: Session, args: argparse.Namespace, audited: dict[str, dict[int, str]], draft: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Score only the complete replay. A bounded capture never returns performance metrics."""
    runtime = args.bigcodebench_runtime
    chosen = session.windows_for("grades", args.grade_windows)
    observed: dict[str, dict[str, tuple[str, bool]]] = {}
    usage = {a: Counter(prompt_tokens=0, generated_tokens=0, truncated=0, timeout=0) for a in ARMS}
    for key in chosen:
        folder = checked_path(session.root / "grades" / key)
        plan = session.windows[key]
        records = []
        for slot in plan["schedule"]:
            n, arm, task = slot["position"], slot["condition"], slot["task_id"]
            pair = observed.setdefault(task, {})
            if arm not in ARMS or arm in pair:
                raise ValueError("Repeated BigCodeBench observation")
            raw = pinned(args.responses / key / f"{n:03}.response.json", audited[key][n])
            solution, meta = completion(raw)
            status, digest = session.observe(folder / f"{n:03}", session.tasks[task], solution, runtime)
            records.append(sha256(encode([audited[key][n], digest])))
            truncated = meta["finish_reason"] == "length"
            pair[arm] = (status, truncated)
            usage[arm].update(
                prompt_tokens=meta["prompt_tokens"],
                generated_tokens=meta["generated_tokens"],
                truncated=int(truncated),
                timeout=int(status == "timeout"),
            )
        _seal(folder, plan, records, runtime, args.records_sha256)
    if runtime is not None:
        return dict(graded_windows=chosen, graded_responses=sum(map(len, observed.values()))), {}

    pairs: list[Pair] = []
    order: dict[str, list[Pair]] = {}
    outcomes = []
    if set(observed) != set(session.tasks):
        raise ValueError("Missing or unexpected BigCodeBench responses")
    for task_row in draft["pairs"]:
        row = observed[task_row["publisher_id_sha256"]]
        if set(row) != set(ARMS):
            raise ValueError("Incomplete BigCodeBench pair")
        passed = {a: row[a][0] == "pass" for a in ARMS}
        pairs.append({a: {"module": passed[a]} for a in ARMS})
        order.setdefault(next(iter(row)), []).append(pairs[-1])
        outcomes.append({**task_row, **passed})
    report = dict(
        overall=compare(pairs, "module"),
        by_first={a: compare(group, "module") for a, group in order.items()},
        statuses=paired_status(observed.values()),
        usage=usage,
        declared_tests_per_condition=sum(native.cases(t) for t in session.tasks.values()),
    )
    return {FAMILY: report}, {FAMILY: dict(draft, pairs=outcomes)}
