"""Replay the public interval contract against the installed example."""

import json
import runpy
import sys
from itertools import product
from pathlib import Path

from pydantic import ValidationError


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def check(example: Path) -> dict[str, int]:
    api = runpy.run_path(str(example))
    bounds = api["Bounds"]
    changes = api["PATCH"]
    initial = {"firstIndex": 2, "lastIndex": 5, "label": "north", "enabled": False}
    keys = set(initial)
    without_default = keys - {"enabled"}
    for schema, required in (
        (changes.json_schema(mode="validation"), set()),
        (bounds.model_json_schema(mode="validation"), without_default),
        (bounds.model_json_schema(mode="serialization"), keys),
    ):
        require(set(schema["properties"]) == keys, "wire names")
        require(set(schema.get("required", [])) == required, "required keys")
        require(schema.get("additionalProperties") is False, "unknown keys")
    defaulted = bounds.model_validate({k: initial[k] for k in without_default})
    require(json.loads(defaulted.model_dump_json()) == initial | {"enabled": True}, "default output")
    original = bounds.model_validate(initial)
    missing = object()
    accepted = rejected = 0
    for row in product((missing, 0, 7), (missing, 1, 8), (missing, None, ""), (missing, True, False)):
        patch = {key: value for key, value in zip(initial, row, strict=True) if value is not missing}
        expected = initial | patch
        valid = expected["firstIndex"] <= expected["lastIndex"]
        for apply, payload in (
            (api["apply_patch"], patch),
            (api["apply_json"], json.dumps(patch).encode()),
        ):
            try:
                result = apply(original, payload)
            except ValidationError:
                require(not valid, "valid interval rejected")
                rejected += 1
            else:
                require(valid, "invalid interval accepted")
                require(result.model_dump() == expected, "mapping output")
                wire = result.model_dump_json()
                require(json.loads(wire) == expected, "wire output")
                require(bounds.model_validate_json(wire) == result, "complete resource round trip")
                require(api["apply_json"](original, wire.encode()) == result, "update round trip")
                internal = result.model_dump(by_alias=False)
                require(internal["first_index"] == expected["firstIndex"], "internal field names")
                accepted += 1
            require(original.model_dump() == initial, "source mutated")
    return {"accepted": accepted, "rejected": rejected}


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), sort_keys=True))
