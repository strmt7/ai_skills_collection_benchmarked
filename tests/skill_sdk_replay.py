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

import pytest
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "artifacts/research/2026-12-18"
STORAGE = RESEARCH / "storage-contracts/requirements.lock"
TABLES = RESEARCH.parent / "2026-12-20/table-writes/requirements.lock"
MESSAGING = ROOT / "tests/fixtures/messaging.lock"
WEB = RESEARCH / "book-responses/requirements.lock"
FIXTURE = STORAGE.parent / "check_storage.py"
SKILLS = ROOT / "included/improved/skills"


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


def replay(python: Path, script: Path, expected: object, *args: Path) -> None:
    result = subprocess.run(
        [python, "-I", "-B", script, *args], cwd=ROOT, check=True, stdout=subprocess.PIPE, timeout=60
    )
    # Compare JSON types too. Python alone equates True with 1 and False with 0.
    assert json.dumps(strict_json(result.stdout), sort_keys=True) == json.dumps(expected, sort_keys=True)


def test_sdk_contracts(sdk: Path) -> None:
    replay(sdk, FIXTURE, recording(FIXTURE))


@pytest.mark.parametrize("sdk", [TABLES], indirect=True, ids=["tables"])
def test_table_writes(sdk: Path) -> None:
    script = TABLES.parent / "replay.py"
    replay(sdk, script, recording(script))
    fixtures = ROOT / "tests/fixtures"
    subprocess.run(
        [sdk, "-I", "-B", fixtures / "run_offline_checks.py", fixtures / "check_table_writes.py", "5"],
        cwd=ROOT,
        check=True,
        timeout=60,
    )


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


@pytest.mark.parametrize(
    ("script", "count"),
    [("check_blob_publication.py", 10), ("check_lake_recovery.py", 7), ("check_files_resume.py", 15)],
)
def test_storage_publication(sdk: Path, script: str, count: int) -> None:
    fixtures = ROOT / "tests/fixtures"
    subprocess.run(
        [sdk, "-I", "-B", fixtures / "run_offline_checks.py", fixtures / script, str(count)],
        cwd=ROOT,
        check=True,
        timeout=60,
    )


@pytest.mark.parametrize(
    ("script", "example", "observation"),
    [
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
    ],
)
def test_storage_regression(sdk: Path, script: Path, example: str, observation: Path | None) -> None:
    helper = SKILLS / example
    record = recording(script) if observation is None else strict_json(observation.read_bytes())
    assert isinstance(record, dict), script
    assert hashlib.sha256(helper.read_bytes()).hexdigest() == record["current_example_sha256"]
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == record["fixture_sha256"]
    replay(sdk, script, record["current"], helper, FIXTURE)


@pytest.mark.parametrize("sdk", [WEB], indirect=True, ids=["web"])
@pytest.mark.parametrize(
    ("check", "example"),
    [
        ("interval-roundtrip/check_interval.py", "pydantic-partial-updates/examples/bounds.py"),
        ("book-responses/check_responses.py", "fastapi-router-contracts/examples/books.py"),
    ],
)
def test_web_contracts(sdk: Path, check: str, example: str) -> None:
    script = RESEARCH / check
    record = recording(script)
    assert isinstance(record, dict), script
    replay(sdk, script, record["checks"], SKILLS / example)


@pytest.mark.parametrize("sdk", [WEB], indirect=True, ids=["web"])
@pytest.mark.parametrize(
    ("script", "count"), [("check_web_numbers.py", 3), ("check_book_media.py", 9), ("check_interval_state.py", 10)]
)
def test_web_boundaries(sdk: Path, script: str, count: int) -> None:
    fixtures = ROOT / "tests/fixtures"
    subprocess.run(
        [sdk, "-I", "-B", fixtures / "run_offline_checks.py", fixtures / script, str(count)],
        check=True,
        timeout=60,
    )


@pytest.mark.parametrize("sdk", [MESSAGING], indirect=True, ids=["messaging"])
@pytest.mark.parametrize(
    ("script", "expected"),
    [
        (SKILLS / "azure-eventgrid-python/examples/test_publish.py", 4),
        (ROOT / "tests/fixtures/check_queue_publication.py", 3),
        (SKILLS / "azure-eventhub-python/examples/check_offline.py", 7),
        (SKILLS / "azure-servicebus-python/examples/check_offline.py", 5),
        (RESEARCH.parent / "2026-12-17/messaging-replay/check_delivery.py", 4),
    ],
)
def test_messaging_examples(sdk: Path, script: Path, expected: int) -> None:
    """Run each standalone unittest suite with local imports and a fixed checkout."""
    subprocess.run(
        [sdk, "-I", "-B", ROOT / "tests/fixtures/run_offline_checks.py", script, str(expected)],
        cwd=ROOT,
        env={**os.environ, "MESSAGING_SKILLS": str(SKILLS)},
        check=True,
        timeout=60,
    )


@pytest.mark.skipif(sys.platform != "linux", reason="Ansible local controller replay requires Linux")
@pytest.mark.parametrize("sdk", [ROOT / "tests/fixtures/ansible.lock"], indirect=True)
@pytest.mark.parametrize("kind", ["generator", "validator"])
def test_ansible_examples(sdk: Path, tmp_path: Path, kind: str) -> None:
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

    example = SKILLS / f"ansible-{kind}-current/examples"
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
