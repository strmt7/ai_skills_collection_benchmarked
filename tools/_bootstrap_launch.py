"""Run a development command with the explicitly provisioned package directory."""

from __future__ import annotations

import argparse
import builtins
import runpy
import sys
from importlib.machinery import BuiltinImporter
from pathlib import Path
from textwrap import dedent
from types import ModuleType


def build_parser() -> argparse.ArgumentParser:
    """Define arguments for a managed development command.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the package directory, checkout and command arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    return parser


def _run_code(source: str) -> None:
    """Execute command text in an isolated main module.

    Parameters
    ----------
    source : str
        Python command text passed after -c.
    """
    if sys.version_info >= (3, 14):
        source = dedent(source)
    code = compile(source, "<string>", "exec", dont_inherit=True)
    module = ModuleType("__main__")
    module.__loader__ = BuiltinImporter
    module.__dict__["__builtins__"] = builtins
    previous_main = sys.modules.get("__main__")
    sys.modules["__main__"] = module
    try:
        exec(code, module.__dict__)
    finally:
        if previous_main is None:
            sys.modules.pop("__main__", None)
        else:
            sys.modules["__main__"] = previous_main


def _prepend_import_path(path: Path) -> None:
    sys.path[:] = [str(path), *(entry for entry in sys.path if Path(entry) != path)]


def main(argv: list[str] | None = None) -> int:
    """Execute a command using the selected checkout and package directory.

    Parameters
    ----------
    argv : list[str] or None
        Arguments to parse. None reads the process argument list.

    Returns
    -------
    int
        Zero when the version probe or selected command finishes normally.

    Raises
    ------
    ValueError
        If the command is missing, incomplete or selects an unsupported script.
    OSError
        If the selected checkout or script cannot be resolved.
    SystemExit
        If argument parsing or the launched command exits explicitly.
    """
    args = build_parser().parse_args(argv)
    command = args.command
    if command[:1] == ["--"]:
        command = command[1:]
    if not command:
        raise ValueError("Supply -m MODULE, -c CODE, --version, or a checkout script")
    root = args.root.resolve(strict=True)
    _prepend_import_path(args.packages)
    if command[0] in {"--version", "-V"} and len(command) == 1:
        print(sys.version)
        return 0
    if command[0] in {"-m", "-c"}:
        if len(command) < 2:
            raise ValueError("A module name or code argument is required")
        # Match Python's module/code mode for the explicitly selected checkout.
        _prepend_import_path(root)
        if command[0] == "-m":
            sys.argv = command[1:]
            runpy.run_module(command[1], run_name="__main__", alter_sys=True)
        else:
            sys.argv = ["-c", *command[2:]]
            _run_code(command[1])
        return 0
    script = (root / command[0]).resolve(strict=True)
    if not script.is_relative_to(root) or not script.is_file() or script.suffix != ".py":
        raise ValueError("Development scripts must be Python files in the selected checkout")
    _prepend_import_path(script.parent)
    sys.argv = [str(script), *command[1:]]
    runpy.run_path(str(script), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
