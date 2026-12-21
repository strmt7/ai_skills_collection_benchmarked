"""Run an example suite inside an isolated SDK environment without installing pytest."""

import sys
import unittest
from pathlib import Path


def main(path: Path, expected: int) -> int:
    suite = unittest.defaultTestLoader.discover(str(path.parent), pattern=path.name)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or result.expectedFailures:
        return 1
    if result.testsRun != expected or expected < 1:
        print(f"Expected {expected} checks in {path.name}, ran {result.testsRun}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), int(sys.argv[2])))
