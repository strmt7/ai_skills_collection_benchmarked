"""Use the Azure Files SDK and a real local database with synthetic XML pages."""

import runpy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from xml.sax.saxutils import escape

from azure.storage.fileshare import ShareDirectoryClient

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "artifacts/research/2026-12-18"
fixture = runpy.run_path(str(RESEARCH / "storage-contracts/check_storage.py"))
example = Path.cwd() / "included/improved/skills/azure-files-directory/examples/inventory.py"
inventory = runpy.run_path(str(example))["inventory"]
SNAPSHOT = "2026-01-01T00:00:00.0000000Z"
MARKER = "A+/=&more"


def entry(name, *, folder=False):
    kind = "Directory" if folder else "File"
    return f'<{kind}><Name Encoded="true">{escape(name)}</Name><Properties/></{kind}>'


class Resume(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "inventory.sqlite"
        self.calls = []
        self.pages = {
            ("root", ""): (entry("first") + entry("dir%20A", folder=True), MARKER),
            ("root", MARKER): ("", "last"),
            ("root", "last"): (entry("tail"), ""),
            ("root/dir A", ""): (entry("file%2520name") + entry("sub", folder=True), MARKER),
            ("root/dir A", MARKER): (entry("one"), ""),
            ("root/dir A/sub", ""): (entry("two"), ""),
        }

    def send(self, request, **kwargs):
        url = urlsplit(request.url)
        query = parse_qs(url.query)
        self.assertEqual(request.method, "GET")
        self.assertEqual(query["sharesnapshot"], [SNAPSHOT])
        self.assertEqual(query["maxresults"], ["256"])
        path = unquote(url.path).removeprefix("/samples/")
        marker = query.get("marker", [""])[0]
        key = (path, marker)
        self.calls.append(key)
        if key not in self.pages:
            raise OSError("Page unavailable")
        entries, following = self.pages[key]
        xml = (
            '<EnumerationResults ServiceEndpoint="https://sample.file.core.windows.net/" ShareName="samples" '
            f'DirectoryPath="{escape(path)}"><Prefix/><Marker>{escape(marker)}</Marker><MaxResults>3</MaxResults>'
            f"<Entries>{entries}</Entries><NextMarker>{escape(following)}</NextMarker></EnumerationResults>"
        ).encode()
        reply = fixture["Reply"](request, 200, {"content-type": "application/xml"})
        reply.content_type = "application/xml"
        reply.body = lambda: xml
        return reply

    def collect(self, *, snapshot=SNAPSHOT, path="root", share="samples", account="sample", depth=2, budget=10):
        transport = fixture["LocalTransport"]()
        transport.send = self.send
        with ShareDirectoryClient(
            f"https://{account}.file.core.windows.net",
            share,
            path,
            snapshot=snapshot,
            credential=fixture["FixtureIdentity"](),
            token_intent="backup",
            transport=transport,
            retry_total=0,
        ) as directory:
            return inventory(directory, self.db, max_depth=depth, max_pages=budget)

    def paths(self):
        with closing(sqlite3.connect(self.db)) as db:
            return {row[0] for row in db.execute("SELECT path FROM files")}

    def test_reopen_after_each_page(self):
        for _ in range(5):
            self.assertIs(self.collect(budget=1), False)
        self.assertIs(self.collect(budget=1), True)
        self.assertIs(self.collect(), True)
        self.assertEqual(self.calls, list(self.pages))
        self.assertEqual(self.paths(), {"first", "tail", "dir A/file%20name", "dir A/one", "dir A/sub/two"})

    def test_late_failure_retries_only_uncommitted_page(self):
        key = ("root", "last")
        page = self.pages.pop(key)
        with self.assertRaisesRegex(OSError, "Page unavailable"):
            self.collect()
        self.assertEqual(self.paths(), {"first"})
        self.pages[key] = page
        self.assertTrue(self.collect())
        self.assertEqual(self.calls[:4], [("root", ""), ("root", MARKER), key, key])
        self.assertEqual(len(self.calls), 7)
        self.assertEqual(len(self.paths()), 5)

    def test_checkpoint_bound_to_source(self):
        self.assertFalse(self.collect(budget=1))
        for change in (
            dict(snapshot="2026-02-01T00:00:00.0000000Z"),
            dict(account="other"),
            dict(share="another"),
            dict(path="elsewhere"),
            dict(depth=4),
        ):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "separate inventory"):
                self.collect(**change)
        self.assertEqual(len(self.calls), 1)

    def test_invalid_budget_or_live_source(self):
        for change in (dict(snapshot=None), dict(budget=0), dict(budget=True), dict(depth=-1), dict(depth=0.5)):
            with self.assertRaises(ValueError):
                self.collect(**change)
        self.assertFalse(self.db.exists())
        self.assertFalse(self.calls)

    def test_marker_cycle_is_not_completion(self):
        self.pages["root", "last"] = (entry("uncommitted"), MARKER)
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.collect()
        self.assertEqual(self.paths(), {"first"})
        self.assertEqual(len(self.calls), 3)

    def test_duplicate_path_rolls_back_whole_page(self):
        self.pages["root", "last"] = (entry("second") + entry("first"), "")
        with self.assertRaises(sqlite3.IntegrityError):
            self.collect()
        self.assertEqual(self.paths(), {"first"})
        self.pages["root", "last"] = (entry("second"), "")
        self.assertTrue(self.collect())
        self.assertIn("second", self.paths())

    def test_checkpoint_write_failure_keeps_files_and_marker_together(self):
        self.assertFalse(self.collect(budget=2))
        with closing(sqlite3.connect(self.db)) as db:
            db.execute(
                "CREATE TRIGGER stop BEFORE DELETE ON pending BEGIN SELECT RAISE(ABORT, 'checkpoint failed'); END"
            )
        with self.assertRaisesRegex(sqlite3.IntegrityError, "checkpoint failed"):
            self.collect()
        self.assertEqual(self.paths(), {"first"})
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("DROP TRIGGER stop")
        self.assertTrue(self.collect())
        self.assertEqual(self.calls[2:4], [("root", "last")] * 2)
        self.assertIn("tail", self.paths())

    def test_depth_error_keeps_pending_work(self):
        with self.assertRaises(OverflowError):
            self.collect(depth=1)
        self.assertEqual(self.paths(), {"first", "tail"})
        with self.assertRaises(OverflowError):
            self.collect(depth=1)
        self.assertEqual(self.calls[-2:], [("root/dir A", "")] * 2)

    def test_empty_snapshot(self):
        self.pages["root", ""] = ("", "")
        self.assertTrue(self.collect())
        self.assertTrue(self.collect())
        self.assertEqual(self.calls, [("root", "")])
        self.assertEqual(self.paths(), set())

    def test_file_cannot_replace_queued_directory(self):
        self.assertFalse(self.collect(budget=2))
        key = ("root", "last")
        self.pages[key] = (entry("extra") + entry("dir%20A"), "")
        with self.assertRaises(sqlite3.IntegrityError):
            self.collect()
        self.assertEqual(self.paths(), {"first"})
        self.pages[key] = (entry("extra"), "")
        self.assertTrue(self.collect())
        self.assertEqual(self.calls[2:4], [key, key])
        self.assertIn("dir A/one", self.paths())

    def test_directory_cannot_replace_file(self):
        self.assertFalse(self.collect(budget=2))
        self.pages["root", "last"] = (entry("first", folder=True), "")
        with self.assertRaises(sqlite3.IntegrityError):
            self.collect(budget=1)
        self.assertEqual(self.paths(), {"first"})

    def test_same_page_collision_rolls_back_both_kinds(self):
        self.pages["root", ""] = (entry("a") + entry("a", folder=True), "")
        with self.assertRaises(sqlite3.IntegrityError):
            self.collect(budget=1)
        self.assertEqual(self.paths(), set())
        self.pages["root", ""] = (entry("a"), "")
        self.assertTrue(self.collect())
        self.assertEqual(self.paths(), {"a"})

    def legacy_checkpoint(self, *, conflict=False, complete=False):
        # Rows recorded with the previous writer after four or six SDK pages.
        identity = (
            '["https", "sample.file.core.windows.net", null, "/samples/root", '
            '"2026-01-01T00:00:00.0000000Z", "2026-10-06", null, 2]'
        )
        paths = ["first", "tail", "dir A/file%20name"]
        visited = [("", ""), ("", MARKER), ("", "last"), ("dir A", "")]
        pending = [("dir A", MARKER), ("dir A/sub", "")]
        if complete:
            paths.extend(["dir A/one", "dir A/sub/two"])
            visited.extend(pending)
            pending.clear()
        if conflict:
            paths.append("dir A")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE source (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL)")
            db.execute("CREATE TABLE pending (path TEXT PRIMARY KEY, marker TEXT NOT NULL)")
            db.execute("CREATE TABLE visited (path TEXT, marker TEXT, PRIMARY KEY(path, marker)) WITHOUT ROWID")
            db.execute("CREATE TABLE files (path TEXT PRIMARY KEY) WITHOUT ROWID")
            db.execute("INSERT INTO source VALUES (1, ?)", (identity,))
            db.executemany("INSERT INTO pending VALUES (?, ?)", pending)
            db.executemany("INSERT INTO visited VALUES (?, ?)", visited)
            db.executemany("INSERT INTO files VALUES (?)", [(path,) for path in paths])

    def test_resume_legacy_mid_directory(self):
        self.legacy_checkpoint()
        self.assertTrue(self.collect())
        self.assertEqual(self.calls, list(self.pages)[4:])
        self.assertEqual(self.paths(), {"first", "tail", "dir A/file%20name", "dir A/one", "dir A/sub/two"})
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM entries WHERE directory=1").fetchone(), (2,))

    def test_legacy_conflict_preserves_original_checkpoint(self):
        self.legacy_checkpoint(conflict=True, complete=True)
        before = self.paths()
        with self.assertRaises(sqlite3.IntegrityError):
            self.collect()
        self.assertFalse(self.calls)
        self.assertEqual(self.paths(), before)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (0,))
            self.assertEqual(db.execute("SELECT type FROM sqlite_master WHERE name='files'").fetchone(), ("table",))

    def test_future_version_never_starts_listing(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("PRAGMA user_version=2")
        with self.assertRaisesRegex(ValueError, "version"):
            self.collect()
        self.assertFalse(self.calls)
