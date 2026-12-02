"""Compile the pinned Event Hubs references and exercise SDK checkpoint storage locally."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CATEGORY = Path("by-category/cloud-azure-microsoft-sdks/official-vendor-reference")
REFERENCES = ROOT / "included/skills" / CATEGORY / "azure-eventhub-ts/references"
CALLBACK = ROOT / "included/repaired/skills" / CATEGORY / "azure-eventhub-ts-checkpoint/examples/checkpoint-consumer.ts"
LOCKED = ROOT / "artifacts/repaired-skill-readiness/azure-eventhub-ts-checkpoint-v1"
PINS = {
    REFERENCES / "checkpointing.md": "fcb3cc87352b1bbb32e477a180a755728b812ff15df9713d62eb215f5b92accd",
    REFERENCES / "event-processing.md": "2dfd3929cb8bb0f31260db99ea462864bd1e35b58e468ed31355913a2e0ab28a",
    CALLBACK: "6c890854ff0e5ad38cfae88c61b8f3201d0f1614a0d65fc5042d1996181f0d0d",
    LOCKED / "package.json": "c325209a60db07f68e22a469966eb31cf683ffb47803865994d14a897fa7ea50",
    LOCKED / "package-lock.json": "4fcd6cb1aa8490614c7090aaf89cb7b253337abe884cec5180b4d70f881cf829",
}
EXCERPTS = (
    ("checkpointing.md", "Checkpoint Only on Success", "checkpointOnlyOnSuccess", "consumerClient"),
    ("event-processing.md", "With Error Handling per Event", "checkpointEvenWithFailures", "client"),
    ("checkpointing.md", "Checkpoint on Time Interval", "checkpointOnTimer", "consumerClient"),
)
SDK_FILES = (
    "eventPosition.js",
    "eventProcessor.js",
    "inMemoryCheckpointStore.js",
    "partitionProcessor.js",
    "partitionPump.js",
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pinned_inputs() -> dict[Path, bytes]:
    inputs = {path: path.read_bytes().replace(b"\r\n", b"\n") for path in PINS}
    for path, digest in PINS.items():
        if sha256(inputs[path]) != digest:
            raise ValueError(f"Pinned input changed: {path.relative_to(ROOT)}")
    return inputs


def wrap_references(inputs: dict[Path, bytes]) -> bytes:
    declarations = [
        'import type { ReceivedEventData, SubscriptionEventHandlers } from "@azure/event-hubs";\n',
        "type Handler = (event: ReceivedEventData) => Promise<void>;",
        "type Report = (...values: unknown[]) => void;\n",
    ]
    for filename, heading, function, client in EXCERPTS:
        marker = f"\n### {heading}\n\n```typescript\n"
        markdown = inputs[REFERENCES / filename].decode("utf-8")
        if markdown.count(marker) != 1:
            raise ValueError(f"Missing or ambiguous source fence in {filename}: {heading}")
        _, _, remaining = markdown.partition(marker)
        body, closing, _ = remaining.partition("\n```")
        if not body or not closing:
            raise ValueError(f"Incomplete source fence in {filename}: {heading}")
        declarations.append(
            f"export function {function}(processEvent: Handler, report: Report, now = globalThis.Date.now) {{\n"
            f"  const {client} = {{ subscribe: (handlers: SubscriptionEventHandlers) => handlers }};\n"
            "  const console = { error: report, log: report };\n"
            "  const Date = { now };\n"
            f"{body}\n"
            "  return subscription;\n"
            "}\n"
        )
    return ("\n".join(declarations) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", type=Path, required=True)
    parser.add_argument("--npm-cli", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    node = str(args.node.resolve(strict=True))
    npm = str(args.npm_cli.resolve(strict=True))
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    inputs = pinned_inputs()
    references = wrap_references(inputs)
    control = (HERE / "control.test.ts").read_bytes().replace(b"\r\n", b"\n")
    results = []
    sdk_files = {}
    with tempfile.TemporaryDirectory(prefix="event-hubs-reference-controls-") as temporary:
        work = Path(temporary)
        for name in ("package.json", "package-lock.json"):
            (work / name).write_bytes(inputs[LOCKED / name])
        (work / "checkpoint-consumer.ts").write_bytes(inputs[CALLBACK])
        (work / "control.test.ts").write_bytes(control)
        (work / "references.ts").write_bytes(references)
        tsc = str(work / "node_modules/typescript/bin/tsc")
        commands = [
            ("node", [node, "--version"]),
            ("npm", [node, npm, "--version"]),
            ("install", [node, npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"]),
            (
                "compile",
                [
                    node,
                    tsc,
                    "--strict",
                    "--target",
                    "ES2022",
                    "--module",
                    "NodeNext",
                    "--types",
                    "node",
                    "control.test.ts",
                ],
            ),
            (
                "callbacks",
                [
                    node,
                    "--test",
                    "--test-isolation=none",
                    "--test-concurrency=1",
                    "--test-reporter=tap",
                    "control.test.js",
                ],
            ),
        ]
        for name, command in commands:
            result = subprocess.run(command, cwd=work, capture_output=True, timeout=180, check=False)
            (output / f"{name}.stdout").write_bytes(result.stdout)
            (output / f"{name}.stderr").write_bytes(result.stderr)
            results.append(
                {
                    "name": name,
                    "returncode": result.returncode,
                    "stdout_sha256": sha256(result.stdout),
                    "stderr_sha256": sha256(result.stderr),
                }
            )
            if result.returncode:
                break
            if name == "install":
                sdk_root = work / "node_modules/@azure/event-hubs/dist/commonjs"
                sdk_files = {file: sha256((sdk_root / file).read_bytes()) for file in SDK_FILES}
    callbacks = output / "callbacks.stdout"
    passed = len(results) == len(commands) and all(row["returncode"] == 0 for row in results)
    passed = passed and {b"# tests 7", b"# pass 7", b"# fail 0"}.issubset(callbacks.read_bytes().splitlines())
    report = {
        "schema_version": 1,
        "status": "passed" if passed else "failed",
        "platform": [platform.system(), platform.machine()],
        "inputs": {path.relative_to(ROOT).as_posix(): digest for path, digest in PINS.items()},
        "control_sha256": sha256(control),
        "reproducer_sha256": sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
        "compiled_reference_input_sha256": sha256(references),
        "sdk_commonjs_sha256": sdk_files,
        "commands": results,
        "azure_service_called": False,
        "agent_performance_tested": False,
    }
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
