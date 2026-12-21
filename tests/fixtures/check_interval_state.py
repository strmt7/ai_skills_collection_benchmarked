"""Verify that interval readers preserve field intent and validated snapshots."""

import json
import runpy
import unittest
from pathlib import Path

from pydantic import ValidationError

EXAMPLE = Path(__file__).resolve().parents[2] / "included/improved/skills/pydantic-partial-updates/examples/bounds.py"
ORIGINAL = {"firstIndex": 2, "lastIndex": 5, "label": "North", "enabled": False}


class IntervalState(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(EXAMPLE))
        self.original = self.api["Bounds"].model_validate(ORIGINAL)

    def test_patch_preserves_presence_in_sparse_storage_and_values_in_full_output(self):
        required = {"firstIndex": 2, "lastIndex": 5, "label": None}
        for before in ({}, {"enabled": False}, {"enabled": True}):
            source = required | before
            current = self.api["load_json"](json.dumps(source).encode())
            for change in ({}, {"firstIndex": 0}, {"label": ""}, {"enabled": True}, {"enabled": False}):
                with self.subTest(before=before, change=change):
                    updated = self.api["apply_json"](current, json.dumps(change).encode())
                    sparse = updated.model_dump_json(exclude_unset=True).encode()
                    self.assertEqual(json.loads(sparse), source | change)
                    self.assertEqual(updated.model_dump(), {"enabled": True} | source | change)
                    restored = self.api["load_json"](sparse)
                    self.assertEqual(restored.model_fields_set, updated.model_fields_set)
                    self.assertEqual(restored, updated)
                    self.assertEqual(current.model_dump(exclude_unset=True), source)

    def test_explicit_default_survives_later_mapping_updates(self):
        source = self.api["load_json"](b'{"firstIndex":2,"lastIndex":5,"label":"draft"}')
        changed = self.api["apply_patch"](source, {"label": None})
        self.assertNotIn("enabled", changed.model_fields_set)
        reset = self.api["apply_patch"](changed, {"enabled": True})
        later = self.api["apply_patch"](reset, {"lastIndex": 9})
        self.assertEqual(
            later.model_dump(exclude_unset=True), {"firstIndex": 2, "lastIndex": 9, "label": None, "enabled": True}
        )

    def test_invalid_assignment_or_deletion_cannot_corrupt_a_snapshot(self):
        with self.assertRaises(ValidationError):
            self.original.first_index = 7
        with self.assertRaises(ValidationError):
            del self.original.label
        self.assertEqual(self.original.model_dump(), ORIGINAL)
        self.assertEqual(self.api["load_json"](self.original.model_dump_json().encode()), self.original)

    def test_duplicate_keys_are_rejected_before_both_validators(self):
        for key in (b"firstIndex", b"first\\u0049ndex"):
            document = b'{"firstIndex":9,"' + key + b'":2,"lastIndex":5,"label":null}'
            with self.assertRaisesRegex(ValueError, "Repeated JSON field"):
                self.api["load_json"](document)
            with self.assertRaisesRegex(ValueError, "Repeated JSON field"):
                self.api["apply_json"](self.original, document)
        self.assertEqual(self.original.model_dump(), ORIGINAL)

    def test_full_and_partial_inputs_keep_distinct_required_fields(self):
        load = self.api["load_json"]
        apply = self.api["apply_json"]
        payload = b'{"firstIndex":7,"lastIndex":9}'
        with self.assertRaises(ValidationError):
            load(payload)
        with self.assertRaises(ValidationError):
            apply(self.original, b'{"firstIndex":7}')
        updated = apply(self.original, payload)
        self.assertEqual(updated.model_dump(), ORIGINAL | {"firstIndex": 7, "lastIndex": 9})
        restored = load(updated.model_dump_json().encode())
        self.assertEqual(restored, updated)
        reset = apply(restored, b'{"label":null,"enabled":true}')
        self.assertEqual(load(reset.model_dump_json().encode()), reset)
        self.assertEqual(json.loads(reset.model_dump_json()), updated.model_dump() | {"label": None, "enabled": True})
        self.assertEqual(self.original.model_dump(), ORIGINAL)
