"""Run maintained skill examples explicitly on Linux x86-64, outside unit discovery."""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

SKILLS = Path(__file__).resolve().parents[1] / "included/improved/skills"
HELM = {
    "3.22.2": "ceb5ab7ba9f8e973a79c23fe68b5932dbf4f943cb2de0679aaf54e68794a9ffd",
    "4.3.3": "6cdf79e68da335e67f615c89c9ff090ff4733dbfef5ee8fd5f93ffbdd7460656",
}


def install(directory: Path, url: str, digest: str, member: str) -> Path:
    """Verify a pinned archive and copy only the named CLI to a temporary directory."""
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("The pinned CLI archives require Linux x86-64")
    archive = directory / "download"
    subprocess.run(
        [
            "curl",
            "--disable",
            "--proto",
            "=https",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--max-time",
            "90",
            "--retry",
            "1",
            "--output",
            str(archive),
            url,
        ],
        check=True,
        timeout=200,
    )
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError("CLI archive SHA-256 mismatch")
    tool = directory / Path(member).name
    if url.endswith(".zip"):
        with zipfile.ZipFile(archive) as package, package.open(member) as source, tool.open("wb") as target:
            shutil.copyfileobj(source, target)
    else:
        with tarfile.open(archive, "r:gz") as bundle:
            info = bundle.getmember(member)
            if not info.isfile():
                raise ValueError("Expected a regular executable")
            contents = bundle.extractfile(info)
            if contents is None:
                raise ValueError("Missing executable")
            with contents, tool.open("wb") as target:
                shutil.copyfileobj(contents, target)
    archive.unlink()
    tool.chmod(0o700)
    return tool


class Replay(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="skill-cli-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {"HOME": temp.name, "PATH": os.environ["PATH"], "GOMAXPROCS": "2"}

    def invoke(
        self, *args: str | Path, data: bytes | None = None, status: int = 0, diagnostic: bytes | None = None
    ) -> bytes:
        result = subprocess.run(args, cwd=self.root, env=self.env, input=data, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, status, result.stderr[:400])
        if diagnostic is not None:
            self.assertIn(diagnostic, result.stderr.lower())
        return result.stdout


class BashExample(Replay):
    def test_literal_lines(self) -> None:
        script = SKILLS / "bash-script-generator-current/scripts/count-lines.sh"
        self.invoke("bash", "-n", script)
        path = self.root / "-sample *\nlog"
        path.write_bytes(b"ERROR -n\nINFO -n\nA.*B\nERROR -n")
        for literal, count in [("ERROR", 2), ("-n", 3), (".*", 1), ("missing", 0)]:
            self.assertEqual(self.invoke("bash", script, literal, path.name), f"{count}\n".encode())
        for args in [(), ("x",), ("", path.name), ("a\nb", path.name), ("x", "missing"), ("x", ".")]:
            self.assertEqual(self.invoke("bash", script, *args, status=2), b"")
        grep = self.root / "grep"
        grep.write_text("#!/bin/sh\nprintf '123\\n'\nexit 17\n", encoding="utf-8")
        grep.chmod(0o700)
        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        self.assertEqual(self.invoke("bash", script, "x", path.name, status=17), b"")


class NativeExamples(Replay):
    def test_prometheus(self) -> None:
        tool = install(
            self.root,
            "https://github.com/prometheus/prometheus/releases/download/v3.17.0/prometheus-3.17.0.linux-amd64.tar.gz",
            "9a73a05033c76ccec9dba2285eabdd897d347186908fa79417356f915fdb9427",
            "prometheus-3.17.0.linux-amd64/promtool",
        )
        inputs = SKILLS / "promql-generator-current/references"
        self.invoke(tool, "check", "rules", inputs / "rules.yml")
        self.invoke(tool, "test", "rules", inputs / "test.yml")

    def test_log_pipelines(self) -> None:
        tool = install(
            self.root,
            "https://github.com/grafana/loki/releases/download/v3.7.11/logcli-linux-amd64.zip",
            "105e26da6cc476a204fc7f5e65d81f9f3b8e8da15ae58da14e2b45cc5514aae9",
            "logcli-linux-amd64",
        )
        inputs = SKILLS / "logql-generator-current/references"
        events = (inputs / "events.txt").read_bytes()
        queries = (inputs / "queries.logql").read_text(encoding="utf-8").splitlines()
        expected = [["bad", "edge"], ["invalid", "missing", "out"], ["not-json"]]
        for query, lines in zip(queries[:3], expected, strict=True):
            output = self.invoke(tool, "query", "--stdin", "--quiet", "--output=raw", "--limit=100", query, data=events)
            self.assertEqual(sorted(output.decode().splitlines()), lines)

    def test_helm(self) -> None:
        chart = SKILLS / "helm-generator-current/references/sample"
        for version, digest in HELM.items():
            with self.subTest(version=version):
                tool = install(
                    self.root, f"https://get.helm.sh/helm-v{version}-linux-amd64.tar.gz", digest, "linux-amd64/helm"
                )
                self.invoke(tool, "lint", "--strict", chart)
                self.invoke(tool, "package", chart)
                archive = self.root / "sample-0.1.0.tgz"
                with tarfile.open(archive) as bundle:
                    self.assertCountEqual(
                        bundle.getnames(),
                        [p.relative_to(chart.parent).as_posix() for p in chart.rglob("*") if p.is_file()],
                    )
                for source in (chart, archive):
                    self.check_render(tool, source)
                archive.unlink()

    def check_render(self, tool: Path, chart: Path) -> None:
        command = (tool, "template", "demo", chart)
        default = self.invoke(*command)
        self.assertEqual(default, self.invoke(*command))
        checksums = []
        for flags, message in [((), "hello"), (("--set-string", "config.message=false"), "false")]:
            config, deployment = yaml.safe_load_all(self.invoke(*command, *flags))
            self.assertEqual(config["data"]["MESSAGE"], message)
            spec = deployment["spec"]
            self.assertIs(type(spec["replicas"]), int)
            self.assertEqual(spec["replicas"], 1)
            template = spec["template"]
            self.assertEqual(template["metadata"]["labels"], spec["selector"]["matchLabels"])
            reference = template["spec"]["containers"][0]["envFrom"][0]["configMapRef"]
            self.assertEqual(reference["name"], config["metadata"]["name"])
            checksums.append(template["metadata"]["annotations"]["checksum/config"])
        self.assertNotEqual(checksums[0], checksums[1])
        disabled = yaml.safe_load(self.invoke(*command, "--set", "replicaCount=0,config.enabled=false"))
        self.assertIs(type(disabled["spec"]["replicas"]), int)
        self.assertEqual(disabled["spec"]["replicas"], 0)
        template = disabled["spec"]["template"]
        self.assertNotIn("annotations", template["metadata"])
        self.assertNotIn("envFrom", template["spec"]["containers"][0])
        for option, value in [
            ("--set", "replicaCount=-1"),
            ("--set-string", "replicaCount=0"),
            ("--set-string", "config.enabled=false"),
            ("--set", "config.message=false"),
            ("--set", "replicas=2"),
        ]:
            self.invoke(*command, option, value, status=1, diagnostic=b"schema")


if __name__ == "__main__":
    unittest.main()
