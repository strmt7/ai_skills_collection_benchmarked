"""Exercise the job CLI across source combinations and malformed argument forms."""

import io
import itertools
import json
import runpy
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path


def main(example):
    parse = runpy.run_path(str(example))["parse_settings"]
    token = "unpublished-value"
    rejected = echoed = valid = 0
    for args in (
        [token],
        ["--enable=" + token],
        ["--disable=" + token],
        ["--ret=" + token],
        ["--", token],
        ["--retries", "0", token],
        ["--unknown", token],
        ["--config=" + token, token],
    ):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                parse(args, {})
            except SystemExit as exc:
                assert exc.code == 2 and not out.getvalue() and "--retries" in err.getvalue()
                rejected += 1
                echoed += token in err.getvalue()
                continue
            raise AssertionError("Unexpected successful parse")
    out = io.StringIO()
    with redirect_stdout(out):
        try:
            parse(["--help"], {})
        except SystemExit as exc:
            assert exc.code == 0
    assert all(flag in out.getvalue() for flag in ("--enable", "--disable", "--retries", "--config"))
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "settings.ini"
        for file_flag, file_count in itertools.product((True, False), (0, 7)):
            path.write_text(f"[job]\nenabled={file_flag}\nretries={file_count}\n", encoding="utf-8")
            for ef, ec, cf, cc in itertools.product(
                (None, True, False), (None, 0, 6), (None, True, False), (None, 0, 5)
            ):
                args = ["--config", str(path)]
                env = {}
                if ef is not None:
                    env["JOB_ENABLED"] = str(ef)
                if ec is not None:
                    env["JOB_RETRIES"] = str(ec)
                if cf is not None:
                    args.append("--enable" if cf else "--disable")
                if cc is not None:
                    args.extend(["--retries", str(cc)])
                job = parse(args, env)
                assert job.enabled is next(v for v in (cf, ef, file_flag) if v is not None)
                assert job.retries == next(v for v in (cc, ec, file_count) if v is not None)
                valid += 1
    print(json.dumps(dict(precedence=valid, rejected=rejected, echoed=echoed)))


if __name__ == "__main__":
    main(
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path("included/improved/skills/python-config-precedence/examples/settings.py")
    )
