"""Exercise real Windows process-tree cleanup, including Python venv launchers."""

import os
import sys

import pytest
from _windows_owned_python import run_python

pytestmark = pytest.mark.skipif(os.name != "nt", reason="native Windows job controls")


@pytest.mark.parametrize("case", ["normal", "timeout", "output-limit"])
def test_owned_interpreter_cleanup(tmp_path, case):
    if case == "normal":
        code = "import sys;print(sys.flags.isolated);print('native-control-complete')"
    elif case == "timeout":
        code = "import subprocess,sys,time;p=subprocess.Popen([sys.executable,'-I','-S','-B','-c','import time;time.sleep(60)']);print(p.pid,flush=True);time.sleep(60)"
    else:
        code = "import sys,time\nwhile True:\n sys.stdout.buffer.write(b'x'*65536);sys.stdout.flush();time.sleep(0.002)"
    stdout_path = tmp_path / "stdout.log"
    with stdout_path.open("xb") as stdout, (tmp_path / "stderr.log").open("xb") as stderr:
        exit_code, process = run_python(
            sys.executable,
            code,
            [],
            cwd=tmp_path,
            environment=dict(os.environ),
            stdout=stdout,
            stderr=stderr,
            timeout=2 if case == "timeout" else 15,
            output_limit=32768 if case == "output-limit" else 8 * 1024 * 1024,
        )
    assert process["windows_job"] and process["real_interpreter_gated_before_site"]
    assert process["active_processes_after_cleanup"] == 0
    if case == "normal":
        assert exit_code == 0 and process["termination_reason"] is None
        assert stdout_path.read_text().splitlines() == ["1", "native-control-complete"]
    elif case == "timeout":
        assert exit_code == 124 and process["termination_reason"] == "timeout"
        assert int(stdout_path.read_text().strip()) > 0  # The descendant actually started.
    else:
        assert exit_code == 125 and process["termination_reason"] == "output_limit"
        assert stdout_path.stat().st_size > 32768


@pytest.mark.parametrize(("budget", "status", "reason"), [(12, 0, None), (11, 125, "output_limit")])
def test_output_limit_counts_both_files_after_rewind(tmp_path, budget, status, reason):
    program = """
import os
for fd, payload in ((1, b'first'), (2, b'second!')):
    os.write(fd, payload)
    os.lseek(fd, 0, os.SEEK_SET)
"""
    with (tmp_path / "out").open("xb") as stdout, (tmp_path / "err").open("xb") as stderr:
        code, receipt = run_python(
            sys.executable,
            program,
            [],
            cwd=tmp_path,
            environment=dict(os.environ),
            stdout=stdout,
            stderr=stderr,
            output_limit=budget,
        )
    assert (code, receipt["termination_reason"]) == (status, reason)
    assert receipt["active_processes_after_cleanup"] == 0
    assert (tmp_path / "out").read_bytes() == b"first"
    assert (tmp_path / "err").read_bytes() == b"second!"


def test_capture_preserves_shared_writer_offsets(tmp_path, monkeypatch):
    # A position query can rewind a concurrent writer. Detect it without a timing race.
    def forbidden():
        pytest.fail("the monitor inspected a shared file pointer")

    payload = b'{"Action":"output"}\n'
    program = f"import os, msvcrt\nmsvcrt.setmode(1, os.O_BINARY)\nfor _ in range(4096): os.write(1, {payload!r})"
    with (tmp_path / "events").open("xb") as stdout, (tmp_path / "errors").open("xb") as stderr:
        for stream in (stdout, stderr):
            monkeypatch.setattr(stream, "tell", forbidden)
        code, receipt = run_python(
            sys.executable,
            program,
            [],
            cwd=tmp_path,
            environment=dict(os.environ),
            stdout=stdout,
            stderr=stderr,
            output_limit=len(payload) * 4096,
        )
    assert code == 0 and receipt["termination_reason"] is None
    assert receipt["active_processes_after_cleanup"] == 0
    assert (tmp_path / "events").read_bytes() == payload * 4096
    assert (tmp_path / "errors").read_bytes() == b""
