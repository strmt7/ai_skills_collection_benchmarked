"""Run offline Go controls against the exact published snippet and decoder."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    skill = Path(sys.argv[1])
    source = (skill / "SKILL.md").read_text(encoding="utf-8")
    fence = chr(96) * 3
    if source.count(fence + "go\n") != 1:
        raise ValueError("Expected a single Go example")
    example = source.split(fence + "go\n")[1].split(fence)[0]
    header = 'package httpjson\n\nimport (\n\t"errors"\n\t"net/http"\n\t"strings"\n)\n\n'
    go = Path(sys.argv[2]).resolve(strict=True)
    env = dict(os.environ, GOENV="off", GOTOOLCHAIN="local", GOFLAGS="", GOWORK="off", GOPROXY="off", CGO_ENABLED="0")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        (root / "create.go").write_bytes((header + example).encode())
        shutil.copyfile(skill / "references/decode-json.go", root / "decode.go")
        shutil.copyfile(Path(__file__).with_name("contract_test.go"), root / "contract_test.go")
        subprocess.run(
            [go, "test", "-p=2", "-count=1", "-v", "create.go", "decode.go", "contract_test.go"],
            env=env,
            cwd=root,
            check=True,
            timeout=180,
        )


if __name__ == "__main__":
    main()
