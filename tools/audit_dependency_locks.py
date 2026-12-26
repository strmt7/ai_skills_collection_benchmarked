"""Run pip-audit once per distinct locked version, including inactive platform markers."""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Pin:
    """All owners and distribution hashes of one exact public package version."""

    locks: set[str] = field(default_factory=set)
    hashes: set[str] = field(default_factory=set)


def locked_versions(root: Path) -> dict[str, Pin]:
    """Collect every pin without evaluating markers against the audit host."""
    pins: dict[str, Pin] = {}
    for pattern in ("requirements*-lock.txt", "toolchains/*/requirements*.txt"):
        paths = sorted(root.glob(pattern))
        if not paths:
            raise ValueError(f"No dependency locks matching {pattern}")
        for path in paths:
            relative = path.relative_to(root).as_posix()
            rows = path.read_text(encoding="utf-8").replace("\\\n", " ").splitlines()
            count = 0
            for row in rows:
                if not row.strip() or row.lstrip().startswith("#"):
                    continue
                spec, *hashes = row.split("--hash=")
                requirement = Requirement(spec.strip())
                exact = list(requirement.specifier)
                if len(exact) != 1 or exact[0].operator != "==" or "*" in exact[0].version:
                    raise ValueError(f"{relative} requires an exact version for {requirement.name}")
                if not hashes or not all(re.fullmatch(r"sha256:[0-9a-f]{64}", digest.strip()) for digest in hashes):
                    raise ValueError(f"{relative} requires SHA-256 hashes for {requirement.name}")
                key = f"{canonicalize_name(requirement.name)}=={Version(exact[0].version)}"
                pin = pins.setdefault(key, Pin())
                pin.locks.add(relative)
                pin.hashes.update(digest.strip() for digest in hashes)
                count += 1
            if not count:
                raise ValueError(f"Empty dependency lock {relative}")
    return pins


def batches(pins: dict[str, Pin]) -> list[dict[str, Pin]]:
    """pip-audit accepts only one version of a distribution per input."""
    groups: list[dict[str, Pin]] = []
    counts: Counter[str] = Counter()
    for key, pin in sorted(pins.items()):
        name = key.partition("==")[0]
        index = counts[name]
        if index == len(groups):
            groups.append({})
        groups[index][key] = pin
        counts[name] += 1
    return groups


def audit_batch(group: dict[str, Pin], path: Path) -> list[dict[str, Any]]:
    """Require one advisory response per coordinate and retain the original lock owners."""
    lines = [key + "".join(f" --hash={digest}" for digest in sorted(pin.hashes)) for key, pin in group.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-m",
            "pip_audit",
            "--strict",
            "--disable-pip",
            # Share fresh advisory responses across batches, never across runs or user profiles.
            "--cache-dir",
            str(path.parent / "cache"),
            "--require-hashes",
            "--progress-spinner",
            "off",
            "--format",
            "json",
            "--requirement",
            str(path),
        ],
        stdout=subprocess.PIPE,
        timeout=300,
        check=False,
    )
    if result.returncode not in (0, 1) or not result.stdout:
        raise ValueError(f"pip-audit failed with exit code {result.returncode}")
    records = json.loads(result.stdout)["dependencies"]
    seen: set[str] = set()
    findings = []
    for record in records:
        if not isinstance(record, dict) or not all(isinstance(record.get(k), str) for k in ("name", "version")):
            raise ValueError("Malformed package identity in audit response")
        key = f"{canonicalize_name(record['name'])}=={Version(record['version'])}"
        if key in seen or key not in group or "skip_reason" in record or not isinstance(record.get("vulns"), list):
            raise ValueError(f"Unexpected, skipped or duplicate audit record for {key}")
        seen.add(key)
        for issue in record["vulns"]:
            if (
                not isinstance(issue, dict)
                or not isinstance(issue.get("id"), str)
                or not issue["id"].strip()
                or not isinstance(issue.get("fix_versions"), list)
                or not all(isinstance(v, str) and v.strip() for v in issue["fix_versions"])
            ):
                raise ValueError(f"Malformed advisory for {key}")
            findings.append(
                {
                    "pin": key,
                    "id": issue["id"],
                    "fix_versions": issue["fix_versions"],
                    "locks": sorted(group[key].locks),
                }
            )
    if seen != group.keys():
        raise ValueError(f"Missing audit records for {sorted(group.keys() - seen)}")
    if result.returncode != int(bool(findings)):
        raise ValueError("pip-audit exit code disagrees with findings")
    return findings


def summary(checked: int, findings: list[dict[str, Any]], *, incomplete: bool) -> str:
    """Keep local paths and raw subprocess diagnostics out of the hosted summary."""
    lines = ["## Dependency audit", "", f"Checked {checked} distinct locked versions."]
    if incomplete:
        lines.extend(["", "**Incomplete audit.** Inspect the failed batches in the job log."])
    elif not findings:
        lines.extend(["", "No known advisories reported."])
    if findings:
        lines.extend(["", "| Package | Advisory | Listed fixes | Affected locks |", "| --- | --- | --- | --- |"])
        for issue in findings:
            fixes = ", ".join(issue["fix_versions"]) or "None listed"
            cells = (issue["pin"], issue["id"], fixes, ", ".join(issue["locks"]))
            safe = [html.escape(" ".join(cell.splitlines())).replace("|", "&#124;") for cell in cells]
            lines.append("| " + " | ".join(f"<code>{cell}</code>" for cell in safe) + " |")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print a machine-readable summary")
    parser.add_argument("--summary", type=Path, help="Append a Markdown job summary")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    errors: list[str] = []
    findings: list[dict[str, Any]] = []
    checked = 0
    try:
        pins = locked_versions(ROOT)
        with tempfile.TemporaryDirectory(prefix="dependency-audit-") as directory:
            for index, group in enumerate(batches(pins), 1):
                try:
                    findings.extend(audit_batch(group, Path(directory) / f"{index}.txt"))
                    checked += len(group)
                except (KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired) as error:
                    errors.append(f"Batch {index} failed: {error}")
    except (OSError, ValueError) as error:
        errors.append(str(error))
    if args.summary is not None:
        try:
            with args.summary.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(summary(checked, findings, incomplete=bool(errors)))
        except OSError:
            errors.append("Could not write dependency audit summary")
    ok = not (errors or findings)
    if args.json:
        print(json.dumps({"ok": ok, "checked": checked, "findings": findings, "errors": errors}))
    else:
        print(f"Checked {checked} distinct versions with pip-audit")
        for issue in findings:
            fixes = ", ".join(issue["fix_versions"]) or "no fix listed"
            print(f"{issue['pin']}  {issue['id']}  ({fixes})  {', '.join(issue['locks'])}")
        for message in errors:
            print(message, file=sys.stderr)
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
