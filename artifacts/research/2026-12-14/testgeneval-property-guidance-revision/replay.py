"""Replay the source-bound TestGenEval property-testing development comparison."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read(path: Path):
    return json.loads(path.read_bytes())


def original_parser(source: bytes):
    blob = hashlib.sha1(f"blob {len(source)}\0".encode() + source, usedforsecurity=False).hexdigest()
    if blob != "e6a9ab4eb497fd8fa13073083bb79769890219d6":
        raise ValueError("The original TestGenEval prompt implementation differs")
    module = ast.parse(source, "<verified TestGenEval prompt>")
    prompt_type, = (node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "InstructPrompt")
    scope = {}
    exec(compile(ast.Module(body=[prompt_type], type_ignores=[]), "<verified TestGenEval prompt>", "exec"), scope)
    return scope["InstructPrompt"]()


def verify_members(bundle: zipfile.ZipFile, hashes: dict[str, str]) -> dict[str, bytes]:
    entries = bundle.infolist()
    if len(entries) != len(hashes) or {item.filename for item in entries} != hashes.keys():
        raise ValueError("The evidence member roster differs from the verified index")
    if len(entries) > 65 or sum(item.file_size for item in entries) > 16 * 1024**2:
        raise ValueError("The evidence exceeds the admitted archive limits")
    verified = {}
    for item in entries:
        if item.file_size > 2 * 1024**2:
            raise ValueError(f"Oversized evidence member: {item.filename}")
        raw = bundle.read(item)
        if digest(raw) != hashes[item.filename]:
            raise ValueError(f"Evidence digest differs: {item.filename}")
        verified[item.filename] = raw
    return verified


def frozen_requests(artifact: Path, directory: str, prior: dict[str, str], old: bytes, revised: bytes):
    name = prior["study_directory"]
    if Path(name).name != name or not name.startswith("testgeneval-") or not name.endswith("-budget-study"):
        raise ValueError(f"Unexpected preceding study directory: {name}")
    archive = artifact.parent / name / "evidence.zip"
    if archive.stat().st_size > 2 * 1024**2 or digest(archive.read_bytes()) != prior["archive_sha256"]:
        raise ValueError(f"Preceding archive differs: {name}")
    with zipfile.ZipFile(archive) as earlier:
        requests = {}
        for arm in ("B0", "BK", "BC"):
            member = earlier.getinfo(f"budget-4096/{arm}/request.json")
            if member.file_size > 2 * 1024**2:
                raise ValueError(f"Oversized prior request: {directory} {arm}")
            requests[arm] = earlier.read(member)
    candidate = json.loads(requests["BC"])
    content = candidate["messages"][0]["content"].encode()
    if not content.endswith(old):
        raise ValueError(f"Maintained instruction bytes differ: {directory}")
    candidate["messages"][0]["content"] = (content.removesuffix(old) + revised).decode()
    requests["BR"] = (json.dumps(candidate, ensure_ascii=False, indent=2) + "\n").encode()
    return requests


def verify_row(row, prefix: str, request: bytes, data, parser, get_logs_eval, workspace: Path):
    planned = json.loads(request)
    outcome = row["native"]
    model = row["model"]
    if digest(request) != row["request_sha256"]:
        raise ValueError(f"Frozen request differs: {prefix}")
    if row["status"] != "native-measurement":
        if outcome is not None:
            raise ValueError(f"An unscored row carries a numeric native result: {prefix}")
        return
    response_bytes = data[prefix + "/response.json"]
    response = json.loads(response_bytes)
    if (
        digest(response_bytes) != model["response_sha256"]
        or response["model"] != planned["model"]
        or response["model"] != model["metrics"]["resolved_model"]
        or response["done"] is not True
        or response["prompt_eval_count"] != row["expected_prompt_tokens"]
        or response["eval_count"] != model["metrics"]["generated_tokens"]
        or response["eval_count"] > planned["options"]["num_predict"]
    ):
        raise ValueError(f"The model response is outside its frozen condition: {prefix}")
    prediction = parser.postprocess_output(response["message"]["content"], True)
    if digest(prediction.encode()) != model["prediction_sha256"]:
        raise ValueError(f"Original publisher prediction extraction differs: {prefix}")
    log = workspace / "publisher.eval.log"
    log.write_bytes(data[prefix + "/publisher.eval.log"])
    parsed = get_logs_eval(log.as_posix())
    if set(parsed) != {"full"} or {len(values) for values in parsed["full"].values()} != {1}:
        raise ValueError(f"Expected one publisher measurement: {prefix}")
    if outcome != {key: values[0] for key, values in parsed["full"].items()}:
        raise ValueError(f"Original publisher score differs: {prefix}")


def main(argv: list[str] | None = None) -> int:
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--publisher", type=Path, required=True, help="Checkout of the pinned publisher source")
    args = arguments.parse_args(argv)
    artifact = Path(__file__).resolve().parent
    manual = read(artifact / "manifest.json")
    results = read(artifact / "observations.json")
    if digest((artifact / "observations.json").read_bytes()) != manual["observations_sha256"]:
        raise ValueError("Observation table digest differs")
    old = (artifact / "maintained-skill.md").read_bytes()
    revised = (artifact / "experimental-skill.md").read_bytes()
    if digest(old) != manual["maintained_skill_sha256"] or digest(revised) != manual["revised_skill_sha256"]:
        raise ValueError("Property-testing instruction digest differs")
    publisher = args.publisher.resolve(strict=True)
    package_inputs = ("__init__.py", "constants.py", "swebench_utils.py")
    with tempfile.TemporaryDirectory(prefix="testgeneval-property-replay-") as temporary:
        workspace = Path(temporary)
        package = workspace / "swebench_docker"
        package.mkdir()
        for filename in package_inputs:
            source = (publisher / "swebench_docker" / filename).read_bytes()
            if digest(source) != manual["publisher_parser"][filename]:
                raise ValueError(f"Publisher parser differs: {filename}")
            (package / filename).write_bytes(source)
        sys.path.insert(0, str(workspace))
        try:
            from swebench_docker.swebench_utils import get_logs_eval

            with zipfile.ZipFile(artifact / "native-evidence.zip") as bundle:
                data = verify_members(bundle, manual["member_sha256"])
            prompt_source = publisher / "inference/configs/instruct_prompt.py"
            if digest((publisher / "LICENSE").read_bytes()) != manual["publisher_prompt_source"]["publisher_license_sha256"]:
                raise ValueError("Publisher license bytes differ from the pinned source")
            parser = original_parser(prompt_source.read_bytes())
            observed = 0
            verdicts = {arm: [] for arm in ("B0", "BK", "BC", "BR")}
            for block in results["blocks"]:
                if len(block["order"]) != 4 or set(block["order"]) != verdicts.keys():
                    raise ValueError("A task does not contain every frozen condition")
                inputs = []
                directory = block["directory"]
                prior = manual["preceding_request_archives"][directory]
                requests = frozen_requests(artifact, directory, prior, old, revised)
                for label in block["order"]:
                    row = block["attempts"][label]
                    prefix = block["directory"] + "/" + label
                    verify_row(row, prefix, requests[label], data, parser, get_logs_eval, workspace)
                    native = row["native"]
                    acceptance = None if native is None else native["unfiltered_tests_passed"]
                    if acceptance is not None and type(acceptance) is not bool:
                        raise ValueError("The unfiltered result is not a native boolean")
                    verdicts[label].append(acceptance)
                    observed += native is not None
                    request = json.loads(requests[label])
                    other = {key: value for key, value in request.items() if key != "messages"}
                    inputs.append((other, request["messages"][1]))
                if any(value != inputs[0] for value in inputs):
                    raise ValueError("Task input or settings changed between conditions")
            for label, values in verdicts.items():
                reported = results["counts"][label]
                if (reported["unfiltered_pass"], reported["unfiltered_fail"], reported["native_missing"]) != (
                    values.count(True), values.count(False), values.count(None)
                ):
                    raise ValueError("Reported unfiltered counts differ from the native attempts")
            if len(results["blocks"]) * 4 != results["registered_attempts"]:
                raise ValueError("The complete study denominator was lost")
        finally:
            sys.path.remove(str(workspace))
    print(json.dumps({"scheduled": results["registered_attempts"], "native_replayed": observed}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
