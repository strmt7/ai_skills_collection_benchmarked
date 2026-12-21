"""Check the Path.from_uri boundary without accessing the target file."""

import sys
from pathlib import Path


def main() -> None:
    version = sys.version_info[:2]
    parse = getattr(Path, "from_uri", None)
    if callable(parse) != (version >= (3, 13)):
        raise SystemExit("Unexpected API availability for this Python version")
    if parse is None:
        print("Path.from_uri unavailable as expected")
        return

    target = Path.cwd() / "café #1 100%.txt"
    if parse(target.as_uri()) != target:
        raise SystemExit("File URI round trip failed")
    try:
        parse("file:relative.txt")
    except ValueError:
        print("Round trip passed and relative URI rejected")
    else:
        raise SystemExit("Relative URI unexpectedly accepted")


if __name__ == "__main__":
    main()
