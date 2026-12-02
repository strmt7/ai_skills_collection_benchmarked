"""Check shared instruction routes and a real fixture command without an agent session."""

import argparse
import hashlib
import json
import shlex
import subprocess
from pathlib import Path

CASES = (
    ("shared-only", None, None, True),
    ("root-wrapper", "CLAUDE.md", "@AGENTS.md", True),
    ("scoped-wrapper", ".claude/CLAUDE.md", "@../AGENTS.md", True),
    ("wrong-relative-path", ".claude/CLAUDE.md", "@AGENTS.md", False),
)


def verify_case(parent: Path, node: Path, wrapper: str | None, instruction: str | None) -> dict[str, bool]:
    parent.mkdir()
    commands = {"test": "node --test --test-reporter=tap test.mjs"}
    manifest = parent / "package.json"
    manifest.write_text(json.dumps({"scripts": commands}), encoding="utf-8")
    (parent / "test.mjs").write_text(
        'import { test } from "node:test";\n'
        'import assert from "node:assert/strict";\n'
        'test("fixture renders two items", () => assert.equal(["one", "two"].length, 2));\n',
        encoding="utf-8",
    )
    shared = parent / "AGENTS.md"
    shared.write_text(f"# Shared project instructions\n\n- Test with `{commands['test']}`.\n", encoding="utf-8")
    target = shared
    if wrapper is not None and instruction is not None:
        writer = parent / wrapper
        writer.parent.mkdir(parents=True, exist_ok=True)
        writer.write_text(instruction + "\n", encoding="utf-8")
        target = (writer.parent / writer.read_text(encoding="utf-8").strip().removeprefix("@")).resolve()
    if target != shared or not target.is_file():
        return {"shared_file_resolved": False, "manifest_command_passed": False}
    command, *args = shlex.split(json.loads(manifest.read_bytes())["scripts"]["test"])
    assert command == "node" and "`" + commands["test"] + "`" in target.read_text(encoding="utf-8")
    native = subprocess.run([node, *args], cwd=parent, capture_output=True, check=True, timeout=20)
    assert b"# pass 1" in native.stdout
    return {"shared_file_resolved": True, "manifest_command_passed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", type=Path, required=True)
    parser.add_argument("--node", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    args = parser.parse_args()
    skill = args.skill.read_bytes()
    guidance = skill.decode("utf-8")
    node = args.node.resolve(strict=True)
    stage = args.stage.resolve()
    stage.mkdir(mode=0o700)
    version = subprocess.check_output([node, "--version"], timeout=10).decode().strip()
    rows = []
    for case, wrapper, instruction, success in CASES:
        if success and instruction is not None:
            assert f"`{instruction}`" in guidance
        result = verify_case(stage / (case + " in a project é"), node, wrapper, instruction)
        assert result["shared_file_resolved"] == result["manifest_command_passed"] == success
        rows.append({"case": case, **result})
    print(json.dumps({"node": version, "skill_sha256": hashlib.sha256(skill).hexdigest(), "controls": rows}, indent=2))


if __name__ == "__main__":
    main()
