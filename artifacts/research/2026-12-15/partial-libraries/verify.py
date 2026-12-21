"""Replay a partial-library study from compact outcomes or fresh pinned predictions."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
SIZE = 512
ROUNDS = ("development", "replication")
HEADER = "request\tposition\tpresent\tkept\tabsent\tretained"


class Pair(NamedTuple):
    """The sole relevant document's original rank (zero for a miss), lengths and retention masks."""

    position: int
    present: int
    kept: int
    absent: int
    retained: int


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError(message)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def roster(previous: Path) -> list[str]:
    path = previous / "hits.tsv"
    require(sha(path) == "23885e55fd1891cfa79d77ebb1951e09a4b3d75c050cbf2eb522bcf289f7a2e8", "Study order changed")
    keys = [line.split("\t")[0] for line in path.read_text("utf-8").splitlines()[1:]]
    return keys[:SIZE] + keys[4096 : 4096 + SIZE]


def outcomes(path: Path, keys: list[str]) -> list[Pair]:
    lines = path.read_text("utf-8").splitlines()
    require(len(keys) == SIZE * 2 and len(set(keys)) == len(keys), "Incomplete or repeated roster")
    require(len(lines) == len(keys) + 1 and lines[0] == HEADER, "Unexpected number of pairs or heading")
    pairs = []
    for line, expected in zip(lines[1:], keys, strict=True):
        key, *columns = line.split("\t")
        require(key == expected and len(columns) == 5, "Changed request order or columns")
        row = Pair(*map(int, columns))
        require(0 <= row.position <= row.present <= 3 and 0 <= row.absent <= 3, "Invalid position or length")
        require(0 <= row.kept < 1 << row.present and 0 <= row.retained < 1 << row.absent, "Invalid retention mask")
        pairs.append(row)
    return pairs


def to_mask(panel: list) -> tuple[list[str], int]:
    order, flags = panel
    require(isinstance(order, list) and all(isinstance(s, str) and s for s in order), "Invalid skill IDs")
    require(len(set(order)) == len(order) <= 3, "Duplicate or excess predictions")
    require(isinstance(flags, list) and len(flags) == len(order), "Missing decisions")
    require(all(type(flag) is bool for flag in flags), "Non-boolean retention")
    return order, sum(1 << i for i, flag in enumerate(flags) if flag)


def project(run: Path, bindings: dict[str, str]) -> bytes:
    predictions = run / "predictions.jsonl"
    labels = run / "targets.jsonl"
    require(json.loads((run / "bindings.json").read_bytes()) == bindings, "Run declaration differs")
    for path in (predictions, labels):
        require(sha(path) == bindings[path.name], "Prediction or target changed")
    lines = [HEADER]
    with predictions.open("rb") as left, labels.open("rb") as right:
        for response, truth in zip(left, right, strict=True):
            key, present, absent = json.loads(response)
            label_key, target = json.loads(truth)
            require(key == label_key, "Request and target disagree")
            order, kept = to_mask(present)
            alternatives, retained = to_mask(absent)
            require(target not in alternatives, "Target in absent library")
            position = order.index(target) + 1 if target in order else 0
            lines.append(f"{key[:16]}\t{position}\t{len(order)}\t{kept}\t{len(alternatives)}\t{retained}")
    return ("\n".join(lines) + "\n").encode()


def metrics(rows: list[Pair], strict: bool) -> dict[str, int]:
    first = hits = empty = missing = paired = 0
    for row in rows:
        mask = row.kept if strict else (1 << row.present) - 1
        none = (row.retained if strict else row.absent) == 0
        target = (1 << (row.position - 1)) if row.position else 0
        found = bool(target & mask)
        first += found and not mask & (target - 1)
        hits += found
        empty += not mask
        missing += none
        paired += found and none
    return dict(first=first, hits=hits, present_empty=empty, absent_empty=missing, paired=paired)


def summarize(pairs: list[Pair]) -> dict:
    require(len(pairs) == 2 * SIZE, "Incomplete rounds")
    result = {}
    for number, name in enumerate(ROUNDS):
        sample = pairs[number * SIZE : (number + 1) * SIZE]
        groups = {}
        for group, rows in (("all", sample), ("same_category", sample[::2]), ("uniform", sample[1::2])):
            before, after = metrics(rows, False), metrics(rows, True)
            losses = before["hits"] - after["hits"]
            abstentions = after["absent_empty"] - before["absent_empty"]
            minimum = 20 if group == "all" else 10
            groups[group] = dict(
                count=len(rows),
                baseline=before,
                candidate=after,
                hits_lost=losses,
                present_lists_lost=after["present_empty"] - before["present_empty"],
                absent_lists_removed=abstentions,
                passes=100 * losses <= len(rows) and 100 * abstentions >= minimum * len(rows),
            )
        result[name] = groups
    return result


def verify(folder: Path, previous: Path, run: Path | None = None) -> dict:
    report = json.loads((folder / "results.json").read_bytes())
    for name in ("protocol.md", "outcomes.tsv", "experiment.py"):
        require(sha(folder / name) == report["files"][name], f"Changed study file {name}")
    bindings = report["bindings"]
    require(bindings["experiment"] == report["files"]["experiment.py"], "Prediction code differs")
    require(bindings["previous"] == sha(previous / "verify.py"), "Training projection code differs")
    parent = json.loads((previous / "results.json").read_bytes())
    require(bindings["ranker"] == parent["methods"]["current"], "Ranking code differs")
    require(report["inputs"] == parent["inputs"], "Training files differ")
    if run is not None:
        require(project(run, bindings) == (folder / "outcomes.tsv").read_bytes(), "Outcomes differ")
    result = summarize(outcomes(folder / "outcomes.tsv", roster(previous)))
    require(json.dumps(result, sort_keys=True) == json.dumps(report["results"], sort_keys=True), "Metrics differ")
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, help="Also check outputs from experiment.py")
    return parser


def main(argv: list[str] | None = None) -> int:
    result = verify(HERE, HERE.parent / "body-pair-ranking", build_parser().parse_args(argv).run)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
