"""Report Python declaration shapes without importing the target module."""

from __future__ import annotations

import argparse
import ast
import json
import warnings
from pathlib import Path


def shape(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, object]:
    """Render the argument grammar on a disposable parse tree."""
    args = node.args
    for param in (*args.posonlyargs, *args.args, args.vararg, *args.kwonlyargs, args.kwarg):
        if param is not None:
            param.annotation = None
    args.defaults = [ast.Constant(value=...) for _ in args.defaults]
    args.kw_defaults = [None if value is None else ast.Constant(value=...) for value in args.kw_defaults]
    return {
        "line": node.lineno,
        "name": node.name,
        "async": isinstance(node, ast.AsyncFunctionDef),
        "parameters": ast.unparse(args),
        "decorated": bool(node.decorator_list),
    }


def declarations(path: Path) -> list[dict[str, object]]:
    """List direct module declarations in source order, retaining duplicates."""
    with path.open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("Source too large")
    with warnings.catch_warnings():
        warnings.simplefilter("error", SyntaxWarning)
        # Invalid string escapes use DeprecationWarning on Python 3.11.
        warnings.simplefilter("error", DeprecationWarning)
        tree = ast.parse(raw.decode("utf-8-sig"))
        # Parsing alone misses duplicate arguments and misplaced control flow.
        compile(tree, "<module>", "exec", dont_inherit=True)
    return [shape(node) for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        records = declarations(args.source)
    except (OSError, ValueError, SyntaxError, SyntaxWarning, DeprecationWarning, RecursionError, OverflowError):
        print(json.dumps({"error": "Check file access, UTF-8, Python grammar, syntax warnings and 1 MiB limit"}))
        return 2
    print(json.dumps({"declarations": records}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
