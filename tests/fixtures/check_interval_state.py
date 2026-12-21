"""Verify that interval readers preserve field intent and validated snapshots."""

import itertools
import json
import runpy
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

EXAMPLE = Path.cwd() / "included/improved/skills/pydantic-partial-updates/examples/bounds.py"
ORIGINAL = {"firstIndex": 2, "lastIndex": 5, "label": "North", "enabled": False}


class IntervalState(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(EXAMPLE))
        self.original = self.api["Bounds"].model_validate(ORIGINAL)

    def open_store(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(directory) / "intervals.db"
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        other = sqlite3.connect(path)
        self.addCleanup(other.close)
        db.execute("CREATE TABLE intervals (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, body BLOB NOT NULL)")
        db.executemany(
            "INSERT INTO intervals VALUES (?, 0, ?)", [(key, json.dumps(ORIGINAL).encode()) for key in ("a", "b")]
        )
        db.commit()
        return db, other

    def test_concurrent_change_between_read_and_write(self):
        db, other = self.open_store()
        patch = self.api["patch_row"]
        committed = []

        def interleave(sql):
            if sql.startswith("UPDATE"):
                with other:
                    revision = patch(other, "a", 0, b'{"label":null}')
                committed.append(revision)

        db.set_trace_callback(interleave)
        with self.assertRaises(self.api["RevisionConflict"]), db:
            patch(db, "a", 0, b'{"firstIndex":1}')
        db.set_trace_callback(None)
        self.assertEqual(committed, [1])
        with db:
            self.assertEqual(patch(db, "a", 1, b'{"firstIndex":1}'), 2)
        rows = [(key, rev, json.loads(body)) for key, rev, body in other.execute("SELECT * FROM intervals ORDER BY id")]
        self.assertEqual(rows, [("a", 2, ORIGINAL | {"firstIndex": 1, "label": None}), ("b", 0, ORIGINAL)])

    def test_stale_noop_and_rollback(self):
        db, other = self.open_store()
        patch = self.api["patch_row"]
        before = db.total_changes
        self.assertEqual(patch(db, "a", 0, b'{"enabled":false}'), 0)
        self.assertEqual(db.total_changes, before)
        for key, revision in (("absent", 0), ("a", 1)):
            with self.assertRaises(self.api["RevisionConflict"]):
                patch(db, key, revision, b"{}")
        with self.assertRaises(ValidationError), db:
            patch(db, "a", 0, b'{"lastIndex":4}')
            patch(db, "a", 1, b'{"firstIndex":5}')
        revision, body = other.execute("SELECT revision, body FROM intervals WHERE id='a'").fetchone()
        self.assertEqual((revision, json.loads(body)), (0, ORIGINAL))

    def test_revision_requires_a_distinct_integer_successor(self):
        db, other = self.open_store()
        patch = self.api["patch_row"]
        for invalid in (False, 0.0, -1, 2**63):
            with self.assertRaises(ValueError):
                patch(db, "a", invalid, b"{}")
        limit = 2**63 - 1
        with db:
            db.execute("UPDATE intervals SET revision=? WHERE id='a'", (limit - 1,))
            self.assertEqual(patch(db, "a", limit - 1, b'{"lastIndex":7}'), limit)
        self.assertEqual(patch(db, "a", limit, b"{}"), limit)
        with self.assertRaises(OverflowError):
            patch(db, "a", limit, b'{"lastIndex":8}')
        revision, body = other.execute("SELECT revision, body FROM intervals WHERE id='a'").fetchone()
        self.assertEqual((revision, json.loads(body)), (limit, ORIGINAL | {"lastIndex": 7}))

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

    def test_replacement_matches_sparse_record_across_combinations(self):
        omitted = object()
        keys = ("firstIndex", "lastIndex", "label", "enabled")
        choices = ((omitted, 0, 2, 6), (omitted, 1, 5, 7), (omitted, None, "", "North"), (omitted, False, True))
        replace = self.api["replacement_json"]
        for initial in (omitted, False, True):
            source = {key: value for key, value in ORIGINAL.items() if key != "enabled"}
            if initial is not omitted:
                source["enabled"] = initial
            current = self.api["load_json"](json.dumps(source).encode())
            for values in itertools.product(*choices):
                patch = {key: v for key, v in zip(keys, values, strict=True) if v is not omitted}
                expected = source | patch
                document = json.dumps(patch).encode()
                with self.subTest(source=source, patch=patch):
                    first, last = expected["firstIndex"], expected["lastIndex"]
                    assert type(first) is int and type(last) is int
                    if first > last:
                        with self.assertRaises(ValidationError):
                            replace(current, document)
                    elif expected == source:
                        self.assertIsNone(replace(current, document))
                    else:
                        wire = replace(current, document)
                        self.assertEqual(json.loads(wire), expected)
                        self.assertIsNone(replace(self.api["load_json"](wire), document))
                    self.assertEqual(current.model_dump(exclude_unset=True), source)

    def test_selecting_fields_cannot_enable_a_disabled_interval(self):
        selected = self.original.model_fields_set
        selected.discard("enabled")
        self.assertNotIn("enabled", selected)
        self.assertFalse(self.original.model_dump(exclude_unset=True)["enabled"])
        changed = self.api["apply_json"](self.original, b'{"label":"changed"}')
        self.assertFalse(changed.enabled)
        self.assertEqual(self.original.model_dump(), ORIGINAL)

    def test_external_presence_edits_cannot_change_sparse_storage(self):
        source = {"firstIndex": 1, "lastIndex": 4, "label": None}
        current = self.api["load_json"](json.dumps(source).encode())
        fields = current.model_fields_set
        fields.clear()
        fields.add("enabled")
        self.assertEqual(json.loads(current.model_dump_json(exclude_unset=True)), source)
        self.assertEqual(self.api["apply_patch"](current, {}).model_fields_set, {"first_index", "last_index", "label"})

    def test_explicit_default_needs_one_write_even_when_values_match(self):
        current = self.api["load_json"](b'{"firstIndex":2,"lastIndex":5,"label":null}')
        request = b'{"enabled":true}'
        updated = self.api["apply_json"](current, request)
        self.assertEqual(current, updated)
        self.assertNotEqual(current.model_fields_set, updated.model_fields_set)
        wire = self.api["replacement_json"](current, request)
        self.assertIsInstance(wire, bytes)
        self.assertEqual(json.loads(wire), {"firstIndex": 2, "lastIndex": 5, "label": None, "enabled": True})
        stored = self.api["load_json"](wire)
        self.assertIsNone(self.api["replacement_json"](stored, request))
        self.assertIsNone(self.api["replacement_json"](current, b"{}"))
        self.assertNotIn("enabled", current.model_fields_set)

    def test_sparse_changes_distinguish_rejected_and_repeated_writes(self):
        replace = self.api["replacement_json"]
        request = b'{"label":null,"firstIndex":0}'
        stored = self.api["load_json"](replace(self.original, request))
        self.assertEqual(stored.model_dump(), ORIGINAL | {"label": None, "firstIndex": 0})
        self.assertIsNone(replace(stored, request))
        with self.assertRaises(ValidationError):
            replace(stored, b'{"firstIndex":6}')
        with self.assertRaisesRegex(ValueError, "Repeated JSON field"):
            replace(stored, b'{"enabled":false,"enabled":true}')
        self.assertEqual(self.original.model_dump(), ORIGINAL)
