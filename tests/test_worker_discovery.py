"""Check worker discovery and its evidence boundaries without a daemon or network."""

from __future__ import annotations

import hashlib
import io
import json
import tarfile

import pytest
import qualify_worker_discovery as controller


def replies():
    def skill(name, root=".agents", scope="repo"):
        return dict(
            path=f"/workspace/project/{root}/skills/{name}/SKILL.md",
            name=name,
            description=f"Check fixture {name}.",
            scope=scope,
            enabled=True,
        )

    user = skill("outside-user", scope="user")
    user["path"] = "/workspace/home/.agents/skills/outside-user/SKILL.md"
    profile = skill("profile-slot", scope="user")
    profile["path"] = "/workspace/profile/skills/profile-slot/SKILL.md"
    stages = {
        "empty": [],
        "outside": [user],
        "fixtures": [skill("layer-slot", ".codex"), profile, skill("project-slot")],
        "reset": [],
        "installed": [skill("example")],
        "repeat": [skill("example")],
        "removed": [],
    }
    return {name: {"cwd": "/workspace/project", "skills": skills, "errors": []} for name, skills in stages.items()}


def capture(stages):
    records = []
    init = {
        "codexHome": "/workspace/profile",
        "platformOs": "linux",
        "userAgent": f"trial-qualification/{controller.VERSION} (fixture)",
    }
    for phase, listing in stages.items():
        for row in ({"id": 1, "result": init}, {"id": 2, "result": {"data": [listing]}}):
            records.append(json.dumps(dict(phase=phase, reply=json.dumps(row))))
    return ("\n".join(records) + "\n").encode()


@pytest.mark.parametrize(
    ("phase", "field", "value"),
    [
        ("empty", "skills", "outside"),
        ("reset", "skills", "installed"),
        ("removed", "skills", "installed"),
        ("outside", "skills", []),
        ("fixtures", "skills", "installed"),
        ("repeat", "skills", []),
        ("fixtures", "cwd", "/workspace/other"),
        ("installed", "errors", ["parse failure"]),
    ],
)
def test_phase_inventory(phase, field, value):
    rows = replies()
    assert list(controller.verify_discovery(capture(rows), {"example": "Check fixture example."}).values()) == [
        0,
        1,
        3,
        0,
        1,
        1,
        0,
    ]
    rows[phase][field] = rows[value]["skills"] if field == "skills" and value else value
    with pytest.raises(ValueError):
        controller.verify_discovery(capture(rows), {"example": "Check fixture example."})


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("path", "/workspace/home/.agents/skills/example/SKILL.md"),
        ("enabled", False),
        ("enabled", 1),
        ("pluginId", "fixture"),
        ("scope", "user"),
        ("description", "changed"),
        ("name", "other"),
    ],
)
def test_rejects_replaced_entry(key, value):
    rows = replies()
    rows["installed"]["skills"][0][key] = value
    with pytest.raises(ValueError):
        controller.verify_discovery(capture(rows), {"example": "Check fixture example."})


@pytest.mark.parametrize("description", ["Unrelated routing", "", None, True])
def test_stable_replacement_cannot_change_routing(description):
    rows = replies()
    for phase in ("installed", "repeat"):
        rows[phase]["skills"][0]["description"] = description
    with pytest.raises(ValueError):
        controller.verify_discovery(capture(rows), {"example": "Check fixture example."})


@pytest.mark.parametrize("source", ["installed", "outside"])
def test_duplicate_or_outside_entry(source):
    rows = replies()
    rows["installed"]["skills"].extend(rows[source]["skills"])
    with pytest.raises(ValueError):
        controller.verify_discovery(capture(rows), {"example": "Check fixture example."})


def test_native_response_requires_expected_worker_and_order():
    raw = capture(replies())
    for bad in (
        raw + raw,
        capture(dict(list(replies().items())[:-1])),
        raw.replace(b"/workspace/profile", b"/workspace/other"),
        raw.replace(b"trial-qualification/", b"unknown/"),
        raw.replace(b'"empty"', b'"reset"'),
        raw.replace(b'"phase":', b'"phase":"a","phase":'),
    ):
        with pytest.raises(ValueError):
            controller.verify_discovery(bad, {"example": "Check fixture example."})


@pytest.mark.parametrize(
    "phase,command,summary",
    [
        ("empty", True, controller.COMMAND_WARNING),
        ("empty", False, controller.BUNDLED_WARNING),
        ("fixtures", False, controller.FIXTURE_WARNING),
    ],
)
def test_discovery_warning_matches_worker_and_phase(phase, command, summary):
    stages = replies()
    entries: dict[str, str] | None = {"example": "Check fixture example."}
    if command:
        stages = {"empty": stages["empty"]}
        entries = None

    def replay(target, text, details=None):
        lines = capture(stages).splitlines()
        index = next(i for i, line in enumerate(lines) if json.loads(line)["phase"] == target)
        event = {"method": "configWarning", "params": {"summary": text, "details": details}}
        lines.insert(index + 1, json.dumps({"phase": target, "reply": json.dumps(event)}).encode())
        return controller.verify_discovery(b"\n".join(lines), entries, command_worker=command)

    assert replay(phase, summary)["empty"] == 0
    with pytest.raises(ValueError, match="notification"):
        replay(phase, summary, "A setting was ignored")
    with pytest.raises(ValueError, match="notification"):
        replay(phase, "An unexpected profile was loaded")
    with pytest.raises(ValueError, match="notification"):
        replay("empty", controller.BUNDLED_WARNING if command else controller.COMMAND_WARNING)
    with pytest.raises(ValueError, match="notification"):
        replay("empty", controller.FIXTURE_WARNING)


def test_client_verifies_package_and_executable(tmp_path, monkeypatch):
    def identity(data):
        return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}

    fixture = b"non-executable fixture"
    archive = tmp_path / "fixture.tgz"
    with tarfile.open(archive, mode="w:gz") as stream:
        file = tarfile.TarInfo(controller.MEMBER)
        file.size = len(fixture)
        stream.addfile(file, io.BytesIO(fixture))
    with pytest.raises(ValueError, match="archive"):
        controller.prepare_client(tmp_path, archive)
    monkeypatch.setattr(controller, "ARCHIVE", identity(archive.read_bytes()))
    monkeypatch.setattr(controller, "BINARY", identity(fixture[::-1]))
    with pytest.raises(ValueError, match="executable"):
        controller.prepare_client(tmp_path, archive)
    scratch = tmp_path / "fresh"
    scratch.mkdir()
    monkeypatch.setattr(controller, "BINARY", identity(fixture))
    admitted = controller.prepare_client(scratch, archive)
    assert admitted.path.read_bytes() == fixture
    missing = tmp_path / "missing"
    missing.mkdir()
    with pytest.raises(ValueError, match="Missing client executable"):
        controller.prepare_client(missing, archive, with_helper=True)

    helper = b"fixture helper"
    with tarfile.open(archive, mode="w:gz") as stream:
        for name, data in ((controller.MEMBER + "-code-mode-host", helper), (controller.MEMBER, fixture)):
            file = tarfile.TarInfo(name)
            file.size = len(data)
            stream.addfile(file, io.BytesIO(data))
    monkeypatch.setattr(controller, "ARCHIVE", identity(archive.read_bytes()))
    monkeypatch.setattr(controller, "HELPER_PIN", identity(helper[::-1]))
    with pytest.raises(ValueError, match="Unexpected executable"):
        controller.prepare_client(missing, archive, with_helper=True)
    monkeypatch.setattr(controller, "HELPER_PIN", identity(helper))
    complete = tmp_path / "complete"
    complete.mkdir()
    assert controller.prepare_client(complete, archive, with_helper=True).path.read_bytes() == fixture
    assert (complete / controller.HELPER).read_bytes() == helper


def test_clean_worker_admission_precedes_container_creation(tmp_path):
    client = object.__new__(controller.DockerClient)
    files: dict[str, bytes | controller.NativeInputFile] = dict.fromkeys(controller.clean_inventory(), b"")
    files["package/SKILL.md"] = b"unexpected"
    with pytest.raises(ValueError, match="Package-free worker"):
        controller.inspect_package(client, tmp_path, files, None, ("example", b"fixture"))
    assert not list(tmp_path.iterdir())


def test_clean_discovery_rechecks_worker_contents_and_inventory():
    observed = controller.clean_inventory()
    empty = capture({"empty": replies()["empty"]})
    header = json.dumps(observed).encode() + b"\n"
    assert controller.verify_clean_discovery(header + empty) == {"empty": 0}
    for changed in ({"codex": "0" * 64}, {"SKILL.md": "a" * 64}):
        with pytest.raises(ValueError, match="Unexpected files"):
            controller.verify_clean_discovery(json.dumps(observed | changed).encode() + b"\n" + empty)
    with pytest.raises(ValueError, match="inventory"):
        controller.verify_clean_discovery(header + capture({"empty": replies()["outside"]}))
    with pytest.raises(ValueError, match="Incomplete"):
        controller.verify_clean_discovery(header + capture(replies()))


def test_staging_failure_closes_lease(tmp_path, monkeypatch):
    events = []

    class Lease:
        def __init__(self, *args, **kwargs):
            pass

        def create(self):
            return "fixture"

        def start(self):
            events.append("started")

        def close(self):
            events.append("closed")

    def fail(*args, **kwargs):
        raise ValueError("staging failed")

    monkeypatch.setattr(controller, "ContainerLease", Lease)
    monkeypatch.setattr(controller, "stage_inputs", fail)
    with pytest.raises(ValueError, match="staging failed"):
        controller.inspect_package(
            object.__new__(controller.DockerClient), tmp_path, {}, {"example": "Check fixture example."}
        )
    assert events == ["started", "closed"]


@pytest.mark.parametrize("version", [True, 1.0, 2])
def test_invalid_runtime_rejected_before_staging(tmp_path, monkeypatch, version):
    monkeypatch.setattr(controller, "ROOT", tmp_path.resolve())
    output = tmp_path / ".venv/discovery"
    runtime = tmp_path / "runtime.json"
    runtime.write_text(json.dumps(dict(schema_version=version, image_reference=controller.IMAGE)))
    with pytest.raises(ValueError, match="pinned Linux worker manifest"):
        controller.qualify(tmp_path / "unused.zip", runtime, output, None)
    assert not output.exists()


def closed_stage(helper: bool):
    return dict(
        stage="closed",
        schema_version=2,
        container_id="b" * 64,
        image_id="sha256:" + "c" * 64,
        lease_seconds=360 if helper else 180,
        resources=dict(
            memory_bytes=(1024 if helper else 768) * 2**20,
            tmpfs_bytes=(512 if helper else 432) * 2**20,
            pids_limit=80,
            executable_workspace=True,
            task_workspace=False,
            repository_workspace=True,
            cpu_count=1,
            repository_bytes=128 * 2**20,
            repository_executable=True,
        ),
    )


@pytest.mark.parametrize("helper", [False, True])
@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", 2.0),
        ("container_id", None),
        ("image_id", "unknown"),
        ("lease_seconds", 180.0),
        ("cpu_count", True),
        ("memory_bytes", 2**31),
        ("repository_executable", False),
        ("resources", {}),
    ],
)
def test_worker_replay_enforces_profile(tmp_path, helper, field, value):
    stage = closed_stage(helper)
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs/stdout.native").write_text(json.dumps({"sha256": "a" * 64}))
    client = tmp_path / "client"
    client.mkdir()
    (client / "001-discovery.stdout.native").write_bytes(capture(replies()))
    if helper:
        (client / "002-requests.stdout.native").write_bytes(b"fixture")
    journal = tmp_path / "stage.json"
    journal.write_text(json.dumps(stage))
    entries = {"example": "Check fixture example."}
    controller.read_worker(tmp_path, entries, helper)
    target = stage if field in stage else stage["resources"]
    target[field] = value
    journal.write_text(json.dumps(stage))
    with pytest.raises(ValueError, match="worker lease"):
        controller.read_worker(tmp_path, entries, helper)


def test_offline_recheck_reconciles_evidence(tmp_path, monkeypatch):
    raw = capture(replies())

    def extract(archive, tree):
        tree.mkdir()
        entry = tree / ".agents/skills/example/SKILL.md"
        entry.parent.mkdir(parents=True)
        entry.write_text("---\nname: example\ndescription: Check fixture example.\n---\n")
        (tree / "package-manifest.json").write_text('{"skills":[{"entrypoint":".agents/skills/example/SKILL.md"}]}')
        return {"sha256": hashlib.sha256(archive.read_bytes()).hexdigest(), "skills": 1}

    monkeypatch.setattr(controller.package_skills, "extract", extract)
    monkeypatch.setattr(controller.package_skills, "TOOL_SKILLS", ())
    (tmp_path / "client").mkdir()
    (tmp_path / "inputs").mkdir()
    archive = tmp_path / "input.zip"
    archive.write_bytes(b"fixture")
    out = tmp_path / "client/012-discovery.stdout.native"
    out.write_bytes(raw)
    lease = closed_stage(False)
    stage = tmp_path / "stage.json"
    stage.write_text(json.dumps(lease))
    (tmp_path / "inputs/stdout.native").write_text(json.dumps({"sha256": "a" * 64}))
    measured = dict(
        counts=controller.verify_discovery(raw, {"example": "Check fixture example."}),
        packet_sha256="a" * 64,
        responses_sha256=hashlib.sha256(raw).hexdigest(),
        stage_sha256=hashlib.sha256(stage.read_bytes()).hexdigest(),
        container_sha256=hashlib.sha256(lease["container_id"].encode()).hexdigest(),
        image_id=lease["image_id"],
        resources=lease["resources"],
    )
    result = controller.report(extract(archive, tmp_path / "tree"), controller.WORKER.read_bytes(), measured)
    (tmp_path / "result.json").write_text(json.dumps(result))
    assert controller.check(archive, tmp_path) == result
    assert controller.main(["--check", str(tmp_path), "--archive", str(archive), "--json"]) == 0
    stage.write_text(json.dumps(dict(lease, container_id="d" * 64)))
    with pytest.raises(ValueError, match="Stored result differs"):
        controller.check(archive, tmp_path)
    stage.write_text(json.dumps(lease))
    out.write_bytes(raw + b" ")
    with pytest.raises(ValueError):
        controller.check(archive, tmp_path)
    out.write_bytes(raw)
    archive.write_bytes(b"different package")
    assert controller.main(["--check", str(tmp_path), "--archive", str(archive), "--json"]) == 1
    (tmp_path / "stage.json").write_text('{"stage":"created"}')
    with pytest.raises(ValueError, match="Incomplete lease"):
        controller.check(archive, tmp_path)


@pytest.mark.parametrize(
    "args",
    [
        ["--tree", "a" * 40],
        ["--archive", "package.zip", "--skill", "example"],
        ["--archive", "package.zip", "--library"],
        ["--archive", "package.zip", "--inline"],
        ["--tree", "a" * 40, "--skill", "example", "--inline", "--library"],
        ["--archive", "package.zip", "--tree", "a" * 40],
    ],
)
def test_discovery_rejects_ambiguous_source(args):
    with pytest.raises(SystemExit) as exc:
        controller.main([*args, "--check", "observations"])
    assert exc.value.code == 2


def test_preview_replay_rejects_changed_tree(tmp_path, monkeypatch):
    directory = tmp_path / "capture"
    directory.mkdir()
    original = controller.TreePreview("a" * 40, ("example",), False)
    package = {"collection_tree": original.tree}
    result = controller.report(package, controller.WORKER.read_bytes(), {})
    (directory / "result.json").write_text(json.dumps(result))

    def render(source, tree):
        tree.mkdir()
        (tree / controller.package_skills.MANIFEST).write_text('{"skills":[]}')
        return {"collection_tree": source.tree}

    monkeypatch.setattr(controller, "prepare_layout", render)
    monkeypatch.setattr(controller, "expected_entries", lambda *_: {"example": "Check fixture example."})
    monkeypatch.setattr(controller, "measurements", lambda *_: {})
    assert controller.check(original, directory) == result
    with pytest.raises(ValueError, match="Stored result differs"):
        controller.check(controller.TreePreview("b" * 40, original.skills, False), directory)
