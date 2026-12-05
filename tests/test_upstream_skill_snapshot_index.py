"""Complete snapshot lookup parity and bounded traversal controls."""

from pathlib import PurePosixPath

from compare_upstream_skill_trees import Snapshot


def snapshot(paths):
    sha = "a" * 40
    data = {
        "sha": sha,
        "truncated": False,
        "tree": [{"path": path, "type": kind, "mode": mode, "sha": "b" * 40} for path, kind, mode in paths],
    }
    return Snapshot("example/repo", sha, lambda endpoint: data)


class CountedEntries(dict):
    """Count full captured-entry enumerations, not matched value reads."""

    scanned = 0

    def items(self):
        for row in super().items():
            self.scanned += 1
            yield row


def test_complete_snapshot_preserves_capture_order_and_candidate_independence():
    tree = snapshot(
        [
            ("z/a/SKILL.md", "blob", "100644"),
            ("a0/guide.md", "blob", "100644"),
            ("a/é.md", "blob", "100644"),
            ("a/lib", "tree", "040000"),
            ("a/lib/step.md", "blob", "100755"),
            ("a/SKILL.md", "blob", "100644"),
            ("a/module", "commit", "160000"),
            ("a/SKILL.md.note", "blob", "100644"),
            ("SKILL.md", "blob", "100644"),
            ("a/lib/SKILL.md", "blob", "100644"),
        ]
    )
    expected = [
        (path[2:], value) for path, value in tree.root_entries.items() if path.startswith("a/") and value[0] != "tree"
    ]
    assert list(tree.directory("a").items()) == expected
    assert list(tree.directory(".").items()) == [
        (path, value) for path, value in tree.root_entries.items() if value[0] != "tree"
    ]
    assert tree.directory("missing") == {}
    names = tree.same_named_entrypoints(PurePosixPath("old/a/SKILL.md"))
    assert names == ["a/SKILL.md", "z/a/SKILL.md"]
    names.clear()
    assert tree.same_named_entrypoints(PurePosixPath("old/a/SKILL.md")) == ["a/SKILL.md", "z/a/SKILL.md"]
    assert tree.same_named_entrypoints(PurePosixPath("SKILL.md")) == ["SKILL.md"]
    tree.directory("a").clear()
    assert list(tree.directory("a").items()) == expected


def test_complete_snapshot_indexes_each_capture_once():
    paths = [
        (f"skills/s{i:03d}/{filename}", "blob", "100644")
        for i in range(200)
        for filename in ("SKILL.md", "guide.md", "examples/note.md")
    ]
    tree = snapshot(paths)
    counted = CountedEntries(tree.root_entries)
    tree.root_entries = counted
    for i in range(200):
        directory = f"skills/s{i:03d}"
        assert len(tree.directory(directory)) == 3
        assert tree.same_named_entrypoints(PurePosixPath(directory, "SKILL.md")) == [f"{directory}/SKILL.md"]
    assert counted.scanned == len(paths)
