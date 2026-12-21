"""Resume one Azure Files snapshot inventory in a dedicated local SQLite database."""

import json
import sqlite3
from contextlib import closing, nullcontext
from pathlib import Path
from urllib.parse import urlsplit

from azure.core.paging import PageIterator
from azure.storage.fileshare import ShareDirectoryClient


def _initialize(db: sqlite3.Connection, identity: str) -> None:
    with db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            raise ValueError("Unsupported inventory version")
        db.execute("CREATE TABLE IF NOT EXISTS source (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL)")
        saved = db.execute("SELECT identity FROM source WHERE id=1").fetchone()
        if saved is not None and saved[0] != identity:
            raise ValueError("Use a separate inventory for a different source or depth")
        if version == 1:
            if saved is None:
                raise ValueError("Missing inventory source")
            return
        if saved is None:
            db.execute("CREATE TABLE pending (path TEXT PRIMARY KEY, marker TEXT NOT NULL)")
            db.execute("CREATE TABLE visited (path TEXT, marker TEXT, PRIMARY KEY(path, marker)) WITHOUT ROWID")
            db.execute("CREATE TABLE entries (path TEXT PRIMARY KEY, directory INTEGER NOT NULL) WITHOUT ROWID")
            db.execute("INSERT INTO source VALUES (1, ?)", (identity,))
            db.execute("INSERT INTO pending VALUES ('', '')")
        else:
            # Upgrade an earlier checkpoint. An unfinished directory can appear in both queues.
            db.execute("ALTER TABLE files RENAME TO entries")
            db.execute("ALTER TABLE entries ADD COLUMN directory INTEGER NOT NULL DEFAULT 0")
            db.execute(
                "INSERT INTO entries SELECT path, 1 FROM pending WHERE path <> '' "
                "UNION SELECT path, 1 FROM visited WHERE path <> ''"
            )
        db.execute("CREATE VIEW files AS SELECT path FROM entries WHERE directory=0")
        db.execute("PRAGMA user_version=1")


def inventory(root: ShareDirectoryClient, database: Path, *, max_depth: int, max_pages: int) -> bool:
    """Commit at most max_pages pages. Return True only when the entire tree is complete."""
    if type(max_depth) is not int or max_depth < 0 or type(max_pages) is not int or max_pages < 1:
        raise ValueError("Expected a nonnegative depth and a positive page budget")
    if not root.snapshot:
        raise ValueError("Resuming requires a share snapshot")
    url = urlsplit(root.url)
    identity = json.dumps(
        [
            url.scheme,
            url.hostname,
            url.port,
            url.path,
            root.snapshot,
            root.api_version,
            root.allow_trailing_dot,
            max_depth,
        ]
    )
    with closing(sqlite3.connect(database)) as db:
        _initialize(db, identity)
        for _ in range(max_pages):
            task = db.execute("SELECT path, marker FROM pending ORDER BY rowid LIMIT 1").fetchone()
            if task is None:
                return True
            path, marker = task
            client = root.get_subdirectory_client(path) if path else nullcontext(root)
            with client as directory:
                pages = directory.list_directories_and_files(results_per_page=256).by_page(
                    continuation_token=marker or None
                )
                if not isinstance(pages, PageIterator):
                    raise TypeError("Expected an SDK pager with a continuation token")
                entries = list(next(pages))
                following = pages.continuation_token
                if following is not None and not isinstance(following, str):
                    raise TypeError("Unexpected continuation token type")
            with db:
                db.execute("INSERT INTO visited VALUES (?, ?)", task)
                if (
                    following
                    and db.execute("SELECT 1 FROM visited WHERE path=? AND marker=?", (path, following)).fetchone()
                ):
                    raise ValueError("Directory listing repeated a continuation marker")
                for entry in entries:
                    name = entry.name
                    if not name or "/" in name or name in {".", ".."}:
                        raise ValueError("Expected one directory entry name")
                    relative = f"{path}/{name}" if path else name
                    db.execute("INSERT INTO entries VALUES (?, ?)", (relative, int(entry.is_directory)))
                    if entry.is_directory:
                        if relative.count("/") >= max_depth:
                            raise OverflowError("Directory depth limit reached")
                        db.execute("INSERT INTO pending VALUES (?, '')", (relative,))
                if following:
                    db.execute("UPDATE pending SET marker=? WHERE path=?", (following, path))
                else:
                    db.execute("DELETE FROM pending WHERE path=?", (path,))
        return db.execute("SELECT 1 FROM pending LIMIT 1").fetchone() is None
