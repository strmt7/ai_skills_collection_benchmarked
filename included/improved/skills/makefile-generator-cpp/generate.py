"""Write a focused GNU Make C++ executable scaffold without replacing user files."""

from __future__ import annotations

import argparse
import errno
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

LINK_UNAVAILABLE = frozenset({errno.ENOSYS, errno.EOPNOTSUPP, errno.EPERM, errno.EXDEV})


def build_parser() -> argparse.ArgumentParser:
    """Declare the scaffold name, destination, and comparison mode.

    Returns
    -------
    argparse.ArgumentParser
        Parser for generation and read-only comparison.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="ASCII name: letters, digits, dots, underscores or hyphens")
    parser.add_argument("--output", type=Path, default=Path("Makefile"))
    parser.add_argument("--check", action="store_true", help="Compare an existing unmodified scaffold without writing")
    return parser


def _copy_to_new_path(source: Path, output: Path) -> None:
    """Copy the staged bytes into an exclusively allocated destination.

    Parameters
    ----------
    source : Path
        Complete staged Makefile.
    output : Path
        New destination on a file system without hard links.

    Raises
    ------
    OSError
        If the destination cannot be created or the copy cannot finish.
    """
    created = None
    try:
        with source.open("rb") as original, output.open("xb") as target:
            created = os.fstat(target.fileno())
            shutil.copyfileobj(original, target)
    except BaseException as error:
        if created is not None:
            try:
                if os.path.samestat(created, output.lstat()):
                    output.unlink()
            except FileNotFoundError:
                pass
            except OSError as cleanup_error:
                error.add_note(f"Could not remove the incomplete scaffold at {output} ({cleanup_error})")
        raise


def write_scaffold(output: Path, text: str) -> None:
    """Publish a complete scaffold below the requested existing parent.

    Parameters
    ----------
    output : Path
        New Makefile path.
    text : str
        Rendered scaffold to write as UTF-8 with LF line endings.

    Raises
    ------
    OSError
        If the destination already exists or any write or publication fails.
    """
    try:
        stage = tempfile.TemporaryDirectory(prefix=".makefile-", dir=output.parent)
    except (FileNotFoundError, NotADirectoryError) as error:
        raise type(error)(error.errno, error.strerror, os.fspath(output)) from error
    with stage as directory:
        generated = Path(directory) / "Makefile"
        generated.write_text(text, encoding="utf-8", newline="\n")
        try:
            if os.name == "nt":
                generated.rename(output)
            else:
                try:
                    os.link(generated, output)
                except OSError as error:
                    if error.errno not in LINK_UNAVAILABLE:
                        raise
                    _copy_to_new_path(generated, output)
        except FileExistsError as error:
            raise FileExistsError(error.errno, error.strerror, os.fspath(output)) from error


def main(argv: list[str] | None = None) -> int:
    """Generate a Makefile or compare an existing file with the scaffold.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments. None reads the process argument list.

    Returns
    -------
    int
        Zero after printing a successful JSON receipt. File and template
        errors produce a JSON diagnostic and return one.

    Raises
    ------
    SystemExit
        If argparse processes help or invalid arguments.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.name) is None:
        parser.error(
            "--name must start with an ASCII letter or digit and contain only letters, digits, dots, underscores or hyphens"
        )
    try:
        template = (Path(__file__).resolve().parent / "templates/cpp.mk").read_text(encoding="utf-8")
        if template.count("@PROJECT@") != 1:
            raise ValueError("Template must declare exactly one project placeholder")
        expected = template.replace("@PROJECT@", args.name)
        if args.check:
            if args.output.read_text(encoding="utf-8") != expected:
                raise ValueError("Existing Makefile differs from the unmodified scaffold")
        else:
            write_scaffold(args.output, expected)
    except (OSError, ValueError) as exc:
        diagnostic = "\n".join((str(exc), *getattr(exc, "__notes__", ())))
        print(json.dumps({"ok": False, "error": diagnostic}))
        return 1
    print(json.dumps({"ok": True, "checked": args.check, "output": str(args.output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
