"""Measure a qualification reader against a deterministic local sparse-file fixture."""

import argparse
import hashlib
import importlib.util
import json
import tempfile
import tracemalloc
from pathlib import Path
from unittest.mock import patch

from _lib_b.hashing import sha256_file

BYTE_LIMIT = 16 * 1024**2
ARTIFACT_BYTES = 64 * 1024**2


def load_module(path):
    spec = importlib.util.spec_from_file_location("qualification_reader", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def measure(validate, root):
    tracemalloc.start()
    try:
        result = validate(root)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return result, peak


def control(validate, root):
    source = root / "source.py"
    source.write_bytes(b"answer = 42\n")
    evidence = root / "retained.bin"
    with evidence.open("xb") as stream:
        stream.truncate(ARTIFACT_BYTES)
    proof = root / "review.json"
    proof.write_text(
        json.dumps(
            {
                "artifacts": {evidence.name: sha256_file(evidence)},
                "source_sha256": {source.name: sha256_file(source)},
                "scope": "Fixture qualification",
            }
        ),
        encoding="utf-8",
    )
    index = root / "data/native_qualification_index.json"
    index.parent.mkdir()
    index.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "components": [
                    {
                        "id": "fixture",
                        "review": {"path": proof.name, "sha256": sha256_file(proof)},
                        "sources": [source.name],
                    }
                ],
                "historical_reviews": [],
            }
        ),
        encoding="utf-8",
    )
    index_content = index.read_bytes()
    opening = Path.open
    review_reads = 0

    def observed_open(path, *args, **kwargs):
        nonlocal review_reads
        if path == proof:
            review_reads += 1
        return opening(path, *args, **kwargs)

    with patch.object(Path, "open", observed_open):
        normal, artifact_peak = measure(validate, root)
    assert normal["ok"] and review_reads in {1, 2}
    proof.write_bytes(proof.read_bytes().replace(b"Fixture qualification", b"Different declaration"))
    changed = validate(root)
    assert not changed["ok"] and "Qualification bytes differ: review.json" in changed["errors"]
    with index.open("r+b") as stream:
        stream.truncate(ARTIFACT_BYTES)
    oversized, document_peak = measure(validate, root)
    assert oversized["errors"] == ["Qualification document exceeds its byte budget"]
    return {
        "validated_artifact_bytes": ARTIFACT_BYTES,
        "artifact_validation_peak_python_bytes": artifact_peak,
        "review_read_opens": review_reads,
        "changed_review_rejected": True,
        "oversized_document_bytes": ARTIFACT_BYTES,
        "oversized_document_peak_python_bytes": document_peak,
        "document_budget_bytes": BYTE_LIMIT,
        "original_index_sha256": hashlib.sha256(index_content).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    module = load_module(args.implementation)
    with tempfile.TemporaryDirectory(dir=args.scratch) as work:
        print(json.dumps(control(module.validate, Path(work)), indent=2))


if __name__ == "__main__":
    main()
