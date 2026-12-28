"""Frozen BigCodeBench Complete tasks for development. Never select by test or answer content."""

from __future__ import annotations

import ast
import json
import re
from importlib import import_module
from pathlib import Path
from typing import Any

from _evalplus_pilot import SEQUENCES
from _muse_pair import pinned, sha256

DATASET = "v0.1.4-00000-of-00001.parquet"
DATASET_SHA256 = "d9a4965821c9507ebdfb551c288656b2d5fe553234f5183044333ca8a4018267"
SELECTION_SHA256 = "d1e497ae2a21cdf93f5a1ef530efa8dc0ebe0ecb38697564b2c8266b636f4004"
PER_GROUP = 16
GROUPS = ("numpy_or_pandas", "other")
LIBRARIES = frozenset(
    [
        "array",
        "ast",
        "bisect",
        "calendar",
        "collections",
        "copy",
        "csv",
        "dataclasses",
        "datetime",
        "decimal",
        "difflib",
        "enum",
        "fractions",
        "functools",
        "heapq",
        "itertools",
        "json",
        "math",
        "numbers",
        "operator",
        "random",
        "re",
        "statistics",
        "string",
        "struct",
        "textwrap",
        "time",
        "types",
        "typing",
        "unicodedata",
        "uuid",
        "zoneinfo",
        "numpy",
        "pandas",
        "dateutil",
        "pytz",
    ]
)
EXCLUDE = re.compile(
    r"\b(?:accounts?|api|auth\w*|bank\w*|bio\w*|captcha|certificat\w*|ciphers?|credentials?|crypt\w*|cve\w*|"
    r"database\w*|decod\w*|decrypt\w*|dna|download\w*|encod\w*|encrypt\w*|exploit\w*|files?|folders?|genom\w*|"
    r"hash\w*|http\w*|injection\w*|internet|investment\w*|medical|network\w*|password\w*|path\w*|private|"
    r"proteins?|requests?|rna|secret\w*|secur\w*|server\w*|socket\w*|sql\w*|stock\w*|tokens?|urls?|virus\w*|"
    r"vulnerab\w*|web\w*)\b",
    re.IGNORECASE,
)


def select(rows: list[dict[str, Any]]) -> dict[str, str]:
    """Filter original prompts and library metadata, then rank by publisher ID alone."""
    groups: tuple[list[str], list[str]] = ([], [])
    prompts: dict[str, str] = {}
    for row in rows:
        key, prompt = row["task_id"], row["complete_prompt"]
        if not re.fullmatch(r"BigCodeBench/[0-9]+", key) or key in prompts or not prompt.strip():
            raise ValueError("Invalid or repeated BigCodeBench input")
        prompts[key] = prompt
        libs = ast.literal_eval(row["libs"])
        if not isinstance(libs, list) or not libs or not all(isinstance(item, str) for item in libs):
            continue
        roots = {item.split(".")[0] for item in libs}
        if roots <= LIBRARIES and SEQUENCES.search(prompt) and not EXCLUDE.search(prompt):
            groups[int(roots.isdisjoint({"pandas", "numpy"}))].append(key)
    for group in groups:
        if len(group) < PER_GROUP:
            raise ValueError("Incomplete BigCodeBench group")
        group.sort(key=lambda key: sha256(("python-libraries-v1/" + key).encode()))
    chosen = [key for pair in zip(groups[0][:PER_GROUP], groups[1][:PER_GROUP], strict=True) for key in pair]
    if len({prompts[key] for key in chosen}) != len(chosen):
        raise ValueError("Repeated BigCodeBench task content")
    return {key: prompts[key] for key in chosen}


def prompts(path: Path) -> dict[str, str]:
    """The assignment and exposure check require no tests or publisher implementations."""
    read = import_module("pyarrow.parquet").read_table
    table = read(
        import_module("pyarrow").BufferReader(pinned(path, DATASET_SHA256)),
        columns=["task_id", "complete_prompt", "libs"],
        use_threads=False,
    )
    if len(table) != 1140:
        raise ValueError("Changed BigCodeBench population")
    selected = select(table.to_pylist())
    fingerprints = {key: sha256(value.encode()) for key, value in selected.items()}
    ordered = (json.dumps(fingerprints, indent=2) + "\n").encode()
    if sha256(ordered) != SELECTION_SHA256:
        raise ValueError("Changed BigCodeBench allocation")
    return selected


def problems(path: Path) -> list[dict[str, Any]]:
    """Project the original evaluator inputs only after verifying the frozen assignment."""
    assigned = prompts(path)
    read = import_module("pyarrow.parquet").read_table
    table = read(
        import_module("pyarrow").BufferReader(pinned(path, DATASET_SHA256)),
        columns=["task_id", "complete_prompt", "test", "canonical_solution", "entry_point"],
        filters=[("task_id", "in", list(assigned))],
        use_threads=False,
    )
    by_id = {row["task_id"]: row for row in table.to_pylist()}
    if len(by_id) != len(table) or {k: row["complete_prompt"] for k, row in by_id.items()} != assigned:
        raise ValueError("Unexpected BigCodeBench evaluator inputs")
    return [by_id[key] for key in assigned]
