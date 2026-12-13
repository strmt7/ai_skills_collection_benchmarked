"""Check an explicitly owned package graph without modifying its interpreter."""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import platform
import re
import struct
import sys
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    """Define inputs for the bootstrap readiness probe.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the package directory, locks and import checks.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True)
    parser.add_argument("--requirements", type=Path, action="append", default=[])
    parser.add_argument("--import", dest="imports", action="append", default=[])
    parser.add_argument("--require-package-imports", action="store_true")
    return parser


def observation(
    packages: Path, requirements: list[Path], imports: list[str], *, require_package_imports: bool = False
) -> dict[str, object]:
    """Inspect an owned package directory and its declared runtime graph.

    Parameters
    ----------
    packages : Path
        Existing directory containing the selected distributions.
    requirements : list[Path]
        Complete applicable lock files. An empty list requires an empty graph.
    imports : list[str]
        Modules to import as part of the readiness probe.
    require_package_imports : bool
        Require each imported module to originate inside the selected directory.

    Returns
    -------
    dict[str, object]
        Interpreter identity and installed versions, with origins in strict mode.

    Raises
    ------
    ValueError
        If the package directory, lock, graph or requested origin is invalid.
    OSError
        If a required input cannot be read.
    ImportError
        If a required module cannot be imported.
    """
    if not packages.is_dir():
        raise ValueError(f"Owned package directory is missing or invalid: {packages}")
    previous_path = sys.path
    sys.path = [str(packages), *(entry for entry in previous_path if Path(entry) != packages)]
    try:
        return _observe_packages(packages, requirements, imports, require_package_imports=require_package_imports)
    finally:
        sys.path = previous_path


def _observe_packages(
    packages: Path, requirements: list[Path], imports: list[str], *, require_package_imports: bool
) -> dict[str, object]:
    versions: dict[str, str] = {}
    distributions = list(importlib.metadata.distributions(path=[str(packages)]))
    for distribution in distributions:
        name = re.sub(r"[-_.]+", "-", distribution.metadata["Name"]).lower()
        if name in versions:
            raise ValueError(f"Duplicate installed distribution: {name}")
        versions[name] = distribution.version
    expected: dict[str, str] = {}
    if requirements:
        from packaging.requirements import Requirement
        from packaging.utils import canonicalize_name

        for path in requirements:
            statements = path.read_text(encoding="utf-8").replace("\\\n", " ").splitlines()
            for statement in statements:
                statement = statement.split("#", 1)[0].strip()
                if not statement:
                    continue
                requirement = Requirement(statement.split("--hash=", 1)[0].strip())
                if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
                    continue
                pins = list(requirement.specifier)
                if requirement.url or len(pins) != 1 or pins[0].operator != "==" or "*" in pins[0].version:
                    raise ValueError("Bootstrap graphs require exact registry version pins")
                name = canonicalize_name(requirement.name)
                version = pins[0].version
                if name in expected and expected[name] != version:
                    raise ValueError(f"Conflicting locked distribution: {name}")
                expected[name] = version
        if versions != expected:
            raise ValueError("Installed distribution inventory differs from the selected complete locks")
        for distribution in distributions:
            for dependency in distribution.requires or []:
                requirement = Requirement(dependency)
                if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
                    continue
                dependency_version = versions.get(canonicalize_name(requirement.name))
                if dependency_version is None or not requirement.specifier.contains(dependency_version):
                    raise ValueError(f"Unsatisfied installed dependency: {requirement.name}")
    elif versions:
        raise ValueError("A standard-library profile contains undeclared packages")
    origins = {}
    for name in imports:
        module = importlib.import_module(name)
        if require_package_imports:
            origin = getattr(module, "__file__", None)
            if not isinstance(origin, str) or not Path(origin).resolve().is_relative_to(packages.resolve()):
                raise ValueError(f"Selected import did not load from the owned packages: {name}")
            origins[name] = str(Path(origin).resolve())
    return {
        "python": platform.python_version(),
        "prefix": sys.prefix,
        "base_prefix": sys.base_prefix,
        "implementation": sys.implementation.name,
        "bits": struct.calcsize("P") * 8,
        "isolated": sys.flags.isolated,
        "no_user_site": sys.flags.no_user_site,
        "packages": sorted(versions.items()),
        **(
            {"import_origins": origins, "os": platform.system(), "machine": platform.machine()}
            if require_package_imports
            else {}
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Write the observed graph as JSON after the probe succeeds.

    Parameters
    ----------
    argv : list[str] or None
        Arguments to parse. None reads the process argument list.

    Returns
    -------
    int
        Zero after emitting the readiness record.

    Raises
    ------
    ValueError
        If the owned graph fails a readiness check.
    OSError
        If a required input cannot be read.
    ImportError
        If a required module cannot be imported.
    """
    args = build_parser().parse_args(argv)
    print(
        json.dumps(
            observation(
                args.packages, args.requirements, args.imports, require_package_imports=args.require_package_imports
            ),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
