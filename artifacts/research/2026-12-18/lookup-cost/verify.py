"""Check one-lookup accounting against the recorded worker and file observations."""

import json
from pathlib import Path


def check(folder):
    observations = json.loads((folder / "observations.json").read_bytes())
    table = []
    for row in observations:
        direct, library = row["direct"], row["library"]
        if row["target"] not in row["matches"]:
            raise ValueError("Selected guide missing from the default search")
        if direct["neutral"] != library["neutral"] or direct["manifest"] == library["manifest"]:
            raise ValueError("Expected distinct layouts with a common starting request")
        if direct["guide"] != library["guide"] or direct["wrapper"] != library["wrapper"]:
            raise ValueError("Guide or wrapper sizes differ")
        initial = direct["documented"] - library["documented"]
        left = direct["documented"] + direct["wrapper"] + direct["guide"]
        right = library["documented"] + library["wrapper"] + library["guide"] + row["router"] + row["output"]
        table.append([row["skills"], initial, row["router"], row["output"], left - right])
    if [r[0] for r in table] != [1, 4, 8, 48, 52]:
        raise ValueError("Unexpected selection sizes")
    lines = (folder / "README.md").read_text(encoding="utf-8").splitlines()
    actual = [line for line in lines if line.startswith("| ") and line[2:3].isdigit()]
    if actual != ["| " + " | ".join(map(str, values)) + " |" for values in table]:
        raise ValueError("Published comparison differs from recorded observations")
    return table


if __name__ == "__main__":
    print(check(Path(__file__).parent))
