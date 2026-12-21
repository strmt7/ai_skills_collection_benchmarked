"""Verify compact scope observations or regenerate them from the two earlier public training panels."""

import argparse
import hashlib
import json
import runpy
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
LOCKS = {
    "protocol.md": "2ec416fbafca71dc1588fc2f2f642acc0d6a637afbe7e27a21f9edccda99d06f",
    "verify.py": "bca65e9e3b5a351aa192440efa4ec8109a94de66b5383de6402c657d2c97b5b1",
    "results.json": "c88eff31cd26e0964fec4bbabc90b659f6a3f9be0edde1d89722693aa5a71296",
    "_package_ranking.py": "0ff80e42104d95a2c5bd7cd2cc0c78c1410fcee950f07b767d333849c8a10ea8",
    "predictions.jsonl": "ffdb583b09ef046e95afb54aa487ba87138384a1b80c238eada4f30ee9a37812",
    "targets.jsonl": "fdc47d275b13739935e73fbdb78253073e3fc8c5eebf89902c1b2e8afbb7db35",
}


def require(condition):
    if not condition:
        raise ValueError("Study input or result mismatch")


def checked(path):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == LOCKS[path.name])
    return path


def calculate(repo, data, panels):
    previous = repo / "artifacts/research/2026-12-15/body-pair-ranking"
    source = runpy.run_path(str(checked(previous / "verify.py")))
    inputs = json.loads(checked(previous / "results.json").read_bytes())["inputs"]
    # Accept only the measured ranker and the release candidate with identical tokenization.
    ranker = repo / "tools/_package_ranking.py"
    require(
        hashlib.sha256(ranker.read_bytes()).hexdigest()
        in {LOCKS[ranker.name], "7d34baefae19c2e4b4822eafed2ee803d586ed3d9cad41a1b019130caff524f7"}
    )
    tokens = runpy.run_path(str(ranker))["_tokens"]
    pool = list(source["project"](data, inputs).items())
    questions = pool[:512] + pool[4096:4608]
    predicted = checked(panels / "predictions.jsonl").read_bytes().splitlines()
    labels = checked(panels / "targets.jsonl").read_bytes().splitlines()
    needed = defaultdict(list)
    result = []
    for (key, query), pred, label in zip(questions, predicted, labels, strict=True):
        identity, (present, _), (absent, _) = json.loads(pred)
        trial, target = json.loads(label)
        require(key == identity == trial and target not in absent)
        words = set(tokens(query))
        row = [key, present.index(target) + 1 if target in present else 0, len(words), [], []]
        for group, counts in ((present, row[3]), (absent, row[4])):
            for skill in group:
                needed[skill].append((words, counts, len(counts)))
                counts.append(None)
        result.append(row)
    for doc in source["records"](data, "skills", inputs):
        pending = needed.pop(doc["id"], [])
        if pending:
            scope = set(tokens(doc["name"] + " " + doc["description"]))
            other = set(tokens(doc["skill_md"])) - scope
            for words, counts, index in pending:
                counts[index] = [len(scope & words), len(other & words)]
    require(not needed)
    return b"".join((json.dumps(row, separators=(",", ":")) + "\n").encode() for row in result)


def measure(rows):
    by_scope = [r for r in rows if r[3] and r[3][0][0]]
    only_body = [r for r in rows if r[3] and not r[3][0][0]]
    hits = [r for r in rows if r[1]]

    def first(group):
        return {"requests": len(group), "correct": sum(r[1] == 1 for r in group)}

    return dict(
        requests=len(rows),
        scope=first(by_scope),
        instructions_only=first(only_body),
        top_three=len(hits),
        lost=sum(r[3][r[1] - 1][0] == 0 for r in hits),
        already_empty=sum(not r[4] for r in rows),
        empty_without_instruction_only=sum(not any(x[0] for x in r[4]) for r in rows),
    )


def summarize(raw):
    rows = [json.loads(line) for line in raw.splitlines()]
    require(len(rows) == len({r[0] for r in rows}) == 1024)
    for key, rank, n, present, absent in rows:
        require(
            isinstance(key, str)
            and len(key) == 64
            and all(c in "0123456789abcdef" for c in key)
            and type(rank) is int
            and 0 <= rank <= len(present) <= 3
            and len(absent) <= 3
            and type(n) is int
            and n > 0
        )
        for a, b in present + absent:
            require(type(a) is type(b) is int and min(a, b) >= 0 and 1 <= a + b <= n)
    result = {}
    for name, panel in (("development", rows[:512]), ("replication", rows[512:])):
        result[name] = dict(all=measure(panel), same_category=measure(panel[::2]), uniform=measure(panel[1::2]))
    return dict(sha256=hashlib.sha256(raw).hexdigest(), panels=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", nargs=3, type=Path, metavar=("REPO", "DATA", "PANELS"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    checked(HERE / "protocol.md")
    if args.output and not args.rebuild:
        parser.error("--output requires --rebuild")
    raw = calculate(*args.rebuild) if args.rebuild else (HERE / "counts.jsonl").read_bytes()
    result = summarize(raw)
    if args.output:
        args.output.mkdir()
        (args.output / "counts.jsonl").write_bytes(raw)
        (args.output / "summary.json").write_bytes((json.dumps(result, indent=2) + "\n").encode())
    else:
        require(result == json.loads((HERE / "summary.json").read_bytes()))
    print(json.dumps(result["panels"]))


if __name__ == "__main__":
    main()
