"""Compare the exact pre-change and current catalog whitespace implementations."""

import argparse
import ast
import hashlib
import itertools
import json
import re
import subprocess
from pathlib import Path


def implementation(source: bytes):
    tree = ast.parse(source)
    function = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "normalize_text_file"
    )
    namespace = {"re": re}
    exec(compile(ast.Module(body=[function], type_ignores=[]), "build_catalog.py", "exec"), namespace)
    return namespace["normalize_text_file"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Git revision of the previous normalizer")
    parser.add_argument("--candidate", type=Path, default=Path("tools/build_catalog.py"))
    args = parser.parse_args()
    baseline = subprocess.check_output(["git", "show", f"{args.revision}:tools/build_catalog.py"], timeout=20)
    old, new = implementation(baseline), implementation(args.candidate.read_bytes())
    digest = hashlib.sha256()
    count = 0
    for length in range(8):
        for characters in itertools.product(" \t\r\nxé", repeat=length):
            text = "".join(characters)
            output = new(text)
            assert output == old(text), repr(text)
            digest.update(output.encode("utf-8"))
            count += 1
    extended = [
        "\u00a0\tx\v  \n\t",
        "\u2028\u2029\t \r\n🍰\t  ",
        " " * 65536 + "\t" + " x" * 65536,
        "\t " * 65536 + "\r\r\n",
        "ordinary text\n" * 65536,
    ]
    assert all(new(text) == old(text) for text in extended)
    print(
        json.dumps(
            {
                "exhaustive_strings": count,
                "extended_strings": len(extended),
                "normalized_output_sha256": digest.hexdigest(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
