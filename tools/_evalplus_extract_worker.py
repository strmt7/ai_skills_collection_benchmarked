"""Run only the pinned EvalPlus code extractor in a disposable container."""

from __future__ import annotations

import ast
import json
import os
import sys
import zipfile
from importlib import import_module
from pathlib import Path
from typing import Any


def extract(root: Path) -> list[str]:
    """Parse replies as text. Never execute a reply or expose the reference programs."""
    library = Path("/tmp/extractor-lib")
    library.mkdir()
    for path in sorted(root.glob("*.whl")):
        with zipfile.ZipFile(path) as archive:
            archive.extractall(library)
    sys.path.insert(0, str(library))
    tree = import_module("tree_sitter")
    namespace: dict[str, Any] = {
        "ast": ast,
        "tree_sitter_python": import_module("tree_sitter_python"),
        "Parser": tree.Parser,
        "Language": tree.Language,
    }
    # Keep the publisher definitions and constants. Skip dataset and model-client imports.
    for name in ("syncheck", "sanitize"):
        source = library / "evalplus" / (name + ".py")
        module = ast.parse(source.read_bytes(), filename=str(source))
        module.body = [
            node
            for node in module.body
            if isinstance(node, ast.Assign)
            or (isinstance(node, ast.FunctionDef) and node.name not in {"script", "main"})
        ]
        exec(compile(module, str(source), "exec"), namespace)
    entries = json.loads((root / "entries.json").read_bytes())
    return [namespace["sanitize"](code=text, entrypoint=name) for name, text in entries]


if __name__ == "__main__":
    if sys.platform != "linux" or os.getuid() != 65534 or Path(__file__) != Path("/tmp/benchmark-inputs/extract.py"):
        raise SystemExit("Use the isolated EvalPlus controller")
    print(json.dumps(extract(Path(__file__).parent)))
