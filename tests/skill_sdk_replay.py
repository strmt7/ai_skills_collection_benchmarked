"""Run explicitly with pytest on Python 3.14. Keep SDK setup out of ordinary unit runs."""

import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import package_skills
import pytest
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "artifacts/research/2026-12-18"
STORAGE = RESEARCH / "storage-contracts/requirements.lock"
TABLES = RESEARCH.parent / "2026-12-20/table-writes/requirements.lock"
MESSAGING = ROOT / "tests/fixtures/messaging.lock"
WEB = RESEARCH / "book-responses/requirements.lock"
FIXTURE = STORAGE.parent / "check_storage.py"
SKILL_ROOT = Path("included/improved/skills")
SKILLS = ROOT / SKILL_ROOT


@pytest.fixture(scope="module")
def sdk(request: pytest.FixtureRequest) -> Iterator[Path]:
    """Keep each SDK family in its own disposable interpreter."""
    lock = getattr(request, "param", STORAGE)
    with tempfile.TemporaryDirectory(prefix="skill-replay-") as directory:
        env = Path(directory) / "sdk"
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run(["uv", "venv", "--no-config", "--python", sys.executable, env], check=True, timeout=60)
        subprocess.run(
            [
                "uv",
                "pip",
                "sync",
                "--no-config",
                "--python",
                python,
                "--default-index",
                "https://pypi.org/simple",
                "--require-hashes",
                "--only-binary=:all:",
                lock,
            ],
            check=True,
            timeout=180,
        )
        subprocess.run(["uv", "pip", "check", "--python", python], check=True, timeout=60)
        yield python


def recording(script: Path) -> object:
    return strict_json(script.with_name("observed.json").read_bytes())


def replay(python: Path, script: Path, expected: object, *args: Path, cwd: Path = ROOT) -> None:
    result = subprocess.run(
        [python, "-I", "-B", script, *args], cwd=cwd, check=True, stdout=subprocess.PIPE, timeout=60
    )
    # Compare JSON types too. Python alone equates True with 1 and False with 0.
    assert json.dumps(strict_json(result.stdout), sort_keys=True) == json.dumps(expected, sort_keys=True)


STORAGE_CHECKS = (("check_blob_publication.py", 10), ("check_lake_recovery.py", 7), ("check_files_resume.py", 15))
TABLE_CHECKS = ("check_table_writes.py", 5)
WEB_CHECKS = (("check_web_numbers.py", 3), ("check_book_media.py", 9), ("check_interval_state.py", 10))
QUEUE_CHECKS = (ROOT / "tests/fixtures/check_queue_publication.py", 3)


def check_fixture(sdk: Path, root: Path, script: str | Path, count: int) -> None:
    """Load the independent driver from the checkout and the examples from the selected working tree."""
    fixtures = ROOT / "tests/fixtures"
    subprocess.run(
        [sdk, "-I", "-B", fixtures / "run_offline_checks.py", fixtures / script, str(count)],
        cwd=root,
        env={**os.environ, "MESSAGING_SKILLS": str(root / SKILL_ROOT)},
        check=True,
        timeout=60,
    )


def test_sdk_contracts(sdk: Path) -> None:
    replay(sdk, FIXTURE, recording(FIXTURE))


@pytest.mark.parametrize("sdk", [TABLES], indirect=True, ids=["tables"])
def test_table_writes(sdk: Path) -> None:
    script = TABLES.parent / "replay.py"
    replay(sdk, script, recording(script))
    check_fixture(sdk, ROOT, *TABLE_CHECKS)


@pytest.mark.parametrize("invalid", ['{"ok":false,"\\u006fk":true}', "NaN", "1e999"])
@pytest.mark.parametrize("source", ["record", "output"])
def test_reject_ambiguous_evidence(tmp_path: Path, invalid: str, source: str) -> None:
    script = tmp_path / "probe.py"
    ambiguous = '{"checks":[' + invalid + "]}"
    with pytest.raises(ValueError, match="duplicate JSON key|non-finite JSON number"):
        if source == "record":
            script.with_name("observed.json").write_text(ambiguous, encoding="utf-8")
            recording(script)
        else:
            script.write_text(f"print({ambiguous!r})", encoding="utf-8")
            replay(Path(sys.executable), script, {})


def test_storage_examples(sdk: Path) -> None:
    script = RESEARCH / "storage-examples/check_examples.py"
    replay(sdk, script, recording(script), SKILLS)


@pytest.mark.parametrize(("script", "count"), STORAGE_CHECKS)
def test_storage_publication(sdk: Path, script: str, count: int) -> None:
    check_fixture(sdk, ROOT, script, count)


STORAGE_REGRESSIONS: tuple[tuple[Path, str, Path | None], ...] = (
    (
        RESEARCH.parent / "2026-12-20/queue-receipts/check_receipt.py",
        "azure-queue-processing/examples/process.py",
        None,
    ),
    (
        RESEARCH / "blob-completion/check_download.py",
        "azure-blob-download/examples/download.py",
        RESEARCH.parent / "2026-12-21/blob-version/observed.json",
    ),
    (RESEARCH / "lake-offsets/check_append.py", "azure-datalake-append/examples/append.py", None),
    (RESEARCH / "files-listing/check_listing.py", "azure-files-directory/examples/listing.py", None),
)


@pytest.mark.parametrize(("script", "example", "observation"), STORAGE_REGRESSIONS)
def test_storage_regression(sdk: Path, script: Path, example: str, observation: Path | None) -> None:
    check_storage_regression(sdk, ROOT, script, example, observation)


def check_storage_regression(sdk: Path, root: Path, script: Path, example: str, observation: Path | None) -> None:
    helper = root / SKILL_ROOT / example
    record = recording(script) if observation is None else strict_json(observation.read_bytes())
    assert isinstance(record, dict), script
    assert hashlib.sha256(helper.read_bytes()).hexdigest() == record["current_example_sha256"]
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == record["fixture_sha256"]
    replay(sdk, script, record["current"], helper, FIXTURE, cwd=root)


WEB_CONTRACTS = (
    ("interval-roundtrip/check_interval.py", "pydantic-partial-updates/examples/bounds.py"),
    ("book-responses/check_responses.py", "fastapi-router-contracts/examples/books.py"),
)


@pytest.mark.parametrize("sdk", [WEB], indirect=True, ids=["web"])
@pytest.mark.parametrize(("check", "example"), WEB_CONTRACTS)
def test_web_contracts(sdk: Path, check: str, example: str) -> None:
    script = RESEARCH / check
    record = recording(script)
    assert isinstance(record, dict), script
    replay(sdk, script, record["checks"], SKILLS / example)


LAYOUTS = ("direct", "inline", "library")


@pytest.fixture(scope="module")
def installations() -> Iterator[dict[str, Path]]:
    """Build each layout once for all isolated SDK environments."""
    with tempfile.TemporaryDirectory(prefix="skill-install-") as directory:
        root = Path(directory)
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, timeout=30).decode().strip()
        packages = {layout: install_portable(root, layout, revision) for layout in LAYOUTS}
        originals = {layout: (path / "package-manifest.json").read_bytes() for layout, path in packages.items()}
        yield packages
        for layout, path in packages.items():
            check_installed_files(path, originals[layout])


def check_installed_files(root: Path, manifest: bytes) -> None:
    """Catch persistent changes or leftovers from any replay before removing the installation."""
    assert (root / "package-manifest.json").read_bytes() == manifest
    files = strict_json(manifest)["files"]
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert actual == set(files) | {"package-manifest.json"}
    for name, metadata in files.items():
        path = root / name
        assert not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() == metadata["sha256"], name
        if os.name == "posix":
            assert bool(path.stat().st_mode & stat.S_IXUSR) == (metadata["mode"] == "100755"), name


@pytest.fixture(params=LAYOUTS)
def installed(request: pytest.FixtureRequest, installations: dict[str, Path]) -> Path:
    return installations[request.param]


def install_portable(tmp_path: Path, layout: str, revision: str) -> Path:
    """Check all portable payloads against a shared committed snapshot."""
    source = strict_json(
        subprocess.check_output(["git", "show", f"{revision}:data/improved_skills_manifest.json"], cwd=ROOT, timeout=30)
    )
    portable = [item for item in source["skills"] if Path(item["overlay_path"]).parent == SKILL_ROOT]
    ids = [item["skill_id"] for item in portable]
    assert ids and len(ids) == len(set(ids))
    archive = tmp_path / f"{layout}.zip"
    install = tmp_path / f"installed {layout}"
    report = package_skills.export(
        ROOT,
        ids,
        archive,
        maintained=True,
        library=layout == "library",
        inline=layout == "inline",
        expect_commit=revision,
    )
    assert report.get("library", False) is (layout == "library")
    assert report.get("inline", False) is (layout == "inline")
    assert package_skills.verify(archive, rebuild_from=ROOT) == {**report, "manifest_reproduced": True}
    assert package_skills.extract(archive, install) == report
    manifest = strict_json((install / "package-manifest.json").read_bytes())
    assert manifest["collection_commit"] == revision
    assert sorted(row["id"] for row in manifest["skills"]) == sorted(ids)
    installed = install / SKILL_ROOT
    # The catalog normalizes line endings. Compare raw Git bytes instead.
    declared = {f"{item['overlay_path']}/{name}" for item in portable for name in item["package_file_sha256"]}
    expected = set()
    # Read a single tree to avoid unbounded command lines as the collection grows.
    folders = {Path(item["overlay_path"]).name for item in portable}
    for path, mode, _, raw in package_skills.snapshot(ROOT, revision, SKILL_ROOT.as_posix()):
        relative = Path(path).relative_to(SKILL_ROOT)
        if relative.parts[0] not in folders:
            continue
        declared.remove(path)
        expected.add(path)
        target = install / path
        if os.name == "posix":
            assert bool(target.stat().st_mode & stat.S_IXUSR) == (mode == "100755"), path
        data = target.read_bytes()
        if data != raw:
            # The verifier reproduces adjusted citations. Only those documents
            # may differ, with the original retained byte for byte beside them.
            assert target.suffix == ".md" and relative.parts[1] != "provenance", path
            original = installed / relative.parts[0] / "provenance/checkout" / Path(*relative.parts[1:])
            assert original.read_bytes() == raw
            expected.add(original.relative_to(install).as_posix())
            assert revision.encode() in data
            assert hashlib.sha256(data).hexdigest() == manifest["files"][path]["sha256"]
    assert not declared
    assert {file.relative_to(install).as_posix() for file in installed.rglob("*") if file.is_file()} == expected
    return install


@pytest.mark.skipif(sys.platform != "linux", reason="The Bash and GNU Make fixtures require Linux")
def test_installed_cli(installed: Path) -> None:
    script = ROOT / "tests/skill_cli_replay.py"
    subprocess.run(
        [sys.executable, "-I", "-B", script, "--installed", installed, "BashExample", "MakeExample"],
        cwd=installed,
        check=True,
        timeout=120,
    )


def test_installed_storage(sdk: Path, installed: Path) -> None:
    script = RESEARCH / "storage-examples/check_examples.py"
    replay(sdk, script, recording(script), installed / SKILL_ROOT, cwd=installed)
    for case in STORAGE_REGRESSIONS:
        check_storage_regression(sdk, installed, *case)
    for name, count in STORAGE_CHECKS:
        check_fixture(sdk, installed, name, count)


@pytest.mark.parametrize("sdk", [TABLES], indirect=True, ids=["tables"])
def test_installed_tables(sdk: Path, installed: Path) -> None:
    # The recorded driver resolves its example relative to the working directory.
    script = TABLES.parent / "replay.py"
    replay(sdk, script, recording(script), cwd=installed)
    check_fixture(sdk, installed, *TABLE_CHECKS)


@pytest.mark.parametrize("sdk", [WEB], indirect=True, ids=["web"])
def test_installed_web_contracts(sdk: Path, installed: Path) -> None:
    for check, example in WEB_CONTRACTS:
        script = RESEARCH / check
        record = recording(script)
        assert isinstance(record, dict), script
        replay(sdk, script, record["checks"], installed / SKILL_ROOT / example, cwd=installed)
    for name, count in WEB_CHECKS:
        check_fixture(sdk, installed, name, count)


@pytest.mark.parametrize("sdk", [WEB], indirect=True, ids=["web"])
@pytest.mark.parametrize(("script", "count"), WEB_CHECKS)
def test_web_boundaries(sdk: Path, script: str, count: int) -> None:
    check_fixture(sdk, ROOT, script, count)


MESSAGING_EXAMPLES = (
    ("azure-eventgrid-python/examples/test_publish.py", 4),
    ("azure-eventhub-python/examples/check_offline.py", 7),
    ("azure-servicebus-python/examples/check_offline.py", 5),
)
DELIVERY = RESEARCH.parent / "2026-12-17/messaging-replay/check_delivery.py"


@pytest.mark.parametrize("sdk", [MESSAGING], indirect=True, ids=["messaging"])
@pytest.mark.parametrize(
    ("script", "expected"),
    [
        *((SKILLS / name, count) for name, count in MESSAGING_EXAMPLES),
        QUEUE_CHECKS,
        (DELIVERY, 4),
    ],
)
def test_messaging_examples(sdk: Path, script: Path, expected: int) -> None:
    check_fixture(sdk, ROOT, script, expected)


@pytest.mark.parametrize("sdk", [MESSAGING], indirect=True, ids=["messaging"])
def test_installed_messaging(sdk: Path, installed: Path) -> None:
    for name, count in MESSAGING_EXAMPLES:
        check_fixture(sdk, installed, installed / SKILL_ROOT / name, count)
    check_fixture(sdk, installed, DELIVERY, 4)
    check_fixture(sdk, installed, *QUEUE_CHECKS)


@pytest.mark.skipif(sys.platform != "linux", reason="Ansible local controller replay requires Linux")
@pytest.mark.parametrize("sdk", [ROOT / "tests/fixtures/ansible.lock"], indirect=True)
@pytest.mark.parametrize("kind", ["generator", "validator"])
def test_ansible_examples(sdk: Path, tmp_path: Path, kind: str) -> None:
    check_ansible(sdk, tmp_path, kind, SKILLS)


@pytest.mark.skipif(sys.platform != "linux", reason="Ansible local controller replay requires Linux")
@pytest.mark.parametrize("sdk", [ROOT / "tests/fixtures/ansible.lock"], indirect=True)
@pytest.mark.parametrize("kind", ["generator", "validator"])
def test_installed_ansible(sdk: Path, tmp_path: Path, kind: str, installed: Path) -> None:
    check_ansible(sdk, tmp_path, kind, installed / SKILL_ROOT)


def check_ansible(sdk: Path, tmp_path: Path, kind: str, skills: Path) -> None:
    """Check declared effects against disk, including drift and invalid input."""
    command = sdk.with_name("ansible-playbook")
    env = {"HOME": str(tmp_path), "PATH": os.defpath, "ANSIBLE_CONFIG": str(tmp_path / "ansible.cfg")}
    (tmp_path / "ansible.cfg").write_text("[defaults]\n", encoding="utf-8")

    def apply(play: Path, *flags: str, changes: int = 0, failed: bool = False) -> None:
        result = subprocess.run(
            [command, "-i", "localhost,", play, *flags],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            timeout=30,
        )
        assert result.returncode == (2 if failed else 0)
        if failed and kind == "validator":
            assert b"Resolve duplicate queue_size assignments" in result.stdout
        _, marker, summary = result.stdout.rpartition(b"PLAY RECAP")
        assert marker
        recap = summary.splitlines()
        hosts = [line.split() for line in recap if b"unreachable=" in line]
        assert len(hosts) == 1
        assert hosts[0][0] == b"localhost"
        assert b"unreachable=0" in hosts[0]
        assert f"changed={changes}".encode() in hosts[0]
        assert f"failed={int(failed)}".encode() in hosts[0]

        assert b"ignored=0" in hosts[0]
        assert b"rescued=0" in hosts[0]

    example = skills / f"ansible-{kind}-current/examples"
    play = tmp_path / "site.yml"
    play.write_bytes((example / "site.yml").read_bytes())
    args: tuple[str, ...]
    if kind == "generator":
        (tmp_path / "workers.j2").write_bytes((example / "workers.j2").read_bytes())
        target = tmp_path / "workers.conf"
        args = ("-e", '{"workers":4}')
        expected = b"workers=4\n"
    else:
        target = tmp_path / "queue.conf"
        args = ()
        expected = b"queue_size=8\n"

    def snapshot() -> tuple[bytes, int, int, int, int]:
        info = target.lstat()
        assert stat.S_ISREG(info.st_mode)
        return target.read_bytes(), stat.S_IMODE(info.st_mode), info.st_ino, info.st_mtime_ns, info.st_ctime_ns

    def converge() -> None:
        before = snapshot() if os.path.lexists(target) else None
        apply(play, "--check", *args, changes=1)
        if before is None:
            assert not os.path.lexists(target)
        else:
            assert snapshot() == before
        apply(play, *args, changes=1)
        actual = snapshot()
        assert actual[:2] == (expected, 0o600)
        apply(play, *args)
        assert snapshot() == actual

    converge()
    if kind == "generator":
        before = snapshot()
        for value in (True, "4", 0, 33):
            apply(play, "-e", json.dumps({"workers": value}), failed=True)
            assert snapshot() == before
        for count in (1, 32):
            args = ("-e", json.dumps({"workers": count}))
            expected = f"workers={count}\n".encode()
            converge()
        target.write_bytes(b"workers=1\n")
    else:
        target.write_bytes(b"other=keep\nqueue_size=1\n")
        expected = b"other=keep\n" + expected
    converge()
    # A permission-only change must be repaired even when every byte already matches.
    target.chmod(0o640)
    converge()
    if kind == "validator":
        target.write_bytes(b"other=keep\n")
        converge()
        for state in (b"queue_size=1\nqueue_size=8\n", b"queue_size=8\n  queue_size = 8\n"):
            target.write_bytes(state)
            target.chmod(0o640)
            before = snapshot()
            for flags in (("--check",), ()):
                apply(play, *flags, failed=True)
                assert snapshot() == before
        target.write_bytes(b"# queue_size=5\nother=keep\n  queue_size = 1\n")
        expected = b"# queue_size=5\nother=keep\nqueue_size=8\n"
        converge()
