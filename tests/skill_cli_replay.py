"""Run maintained skill examples explicitly on Linux x86-64, outside unit discovery."""

from __future__ import annotations

import gzip
import hashlib
import http.client
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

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
        with tarfile.open(archive, "r:*") as bundle:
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


class MakeExample(Replay):
    def test_directory_is_never_a_report(self) -> None:
        makefile = SKILLS / "makefile-validator-current/examples/Makefile"
        command = ("make", "-rR", "-f", makefile, "-j2", "out/east.txt")
        inputs = (self.root / "heading", self.root / "east.data")
        for path, data in zip(inputs, (b"count\n", b"42\n"), strict=True):
            path.write_bytes(data)
            os.utime(path, (978307200, 978307200))
        target = self.root / "out/east.txt"
        target.mkdir(parents=True)
        marker = target / "keep"
        marker.write_bytes(b"untouched")
        for timestamp in (946684800, 1009843200):
            with self.subTest(timestamp=timestamp):
                os.utime(target, (timestamp, timestamp))
                self.invoke(*command, "-q", status=2)
                self.invoke(*command, status=2)
                self.assertEqual(list(target.iterdir()), [marker])
                self.assertEqual(marker.read_bytes(), b"untouched")
        (self.root / "north.data").write_bytes(b"17\n")
        self.invoke(*command[:-1], "out/north.txt")
        self.assertEqual((self.root / "out/north.txt").read_bytes(), b"count\n17\n")
        marker.unlink()
        target.rmdir()
        self.invoke(*command)
        self.assertEqual(target.read_bytes(), b"count\n42\n")

    def test_directory_appears_at_publication(self) -> None:
        makefile = SKILLS / "makefile-validator-current/examples/Makefile"
        (self.root / "heading").write_bytes(b"count\n")
        (self.root / "east.data").write_bytes(b"42\n")
        # Reproduce the race at the rename boundary without relying on timing.
        wrapper = self.root / "mv"
        wrapper.write_text(
            '#!/bin/sh\nmkdir out/east.txt || exit 3\nPATH="$ORIGINAL_PATH" exec mv "$@"\n', encoding="utf-8"
        )
        wrapper.chmod(0o700)
        self.env["ORIGINAL_PATH"] = self.env["PATH"]
        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        self.invoke("make", "-rR", "-f", makefile, "out/east.txt", status=2)
        output = self.root / "out"
        target = output / "east.txt"
        self.assertEqual(list(output.iterdir()), [target])
        self.assertEqual(list(target.iterdir()), [])

    def test_incremental_reports(self) -> None:
        makefile = SKILLS / "makefile-validator-current/examples/Makefile"
        command = ("make", "-rR", "-f", makefile, "-j2")
        heading = self.root / "heading"
        east = self.root / "east.data"
        west = self.root / "west.data"
        output = self.root / "out"
        first, second = output / "east.txt", output / "west.txt"

        def age(*paths: Path) -> None:
            # Establish strict timestamp ordering even on coarse filesystems.
            for path in paths:
                os.utime(path, (946684800, 946684800))

        heading.write_bytes(b"count\n")
        east.write_bytes(b"12\n")
        west.write_bytes(b"34\n")
        self.invoke(*command)
        self.assertEqual(first.read_bytes(), b"count\n12\n")
        self.assertEqual(second.read_bytes(), b"count\n34\n")
        second.unlink()
        self.invoke(*command[:-1], "-j1")
        self.assertEqual(second.read_bytes(), b"count\n34\n")
        # A newer directory alone must not trigger either recipe.
        age(heading, east, west)
        for path in (first, second):
            os.utime(path, (978307200, 978307200))
        self.invoke(*command, "-q")
        untouched = second.stat().st_mtime_ns

        east.write_bytes(b"56\n")
        self.invoke(*command, "-q", status=1)
        self.invoke(*command)
        self.assertEqual(first.read_bytes(), b"count\n56\n")
        self.assertEqual(second.stat().st_mtime_ns, untouched)
        age(east, west, first, second)
        heading.write_bytes(b"total\n")
        self.invoke(*command)
        self.assertEqual(first.read_bytes(), b"total\n56\n")
        self.assertEqual(second.read_bytes(), b"total\n34\n")

        age(first, heading)
        east.write_bytes(b"78\ninvalid\n")
        self.invoke(*command, status=2)
        self.assertEqual(first.read_bytes(), b"total\n56\n")
        self.assertEqual(set(output.iterdir()), {first, second})
        east.write_bytes(b"78\n")
        self.invoke(*command)
        self.assertEqual(first.read_bytes(), b"total\n78\n")
        self.invoke(*command, "-q")


class BashExample(Replay):
    def test_compressed_records(self) -> None:
        script = SKILLS / "bash-script-validator-current/scripts/has-record.sh"
        self.invoke("bash", "-n", script)
        path = self.root / "-sample *\nrecords.gz"
        raw = b"ready\n" + b"pending\n" * 65536 + b"-n\na.*b\nlast"
        stream = gzip.compress(raw, mtime=0)
        path.write_bytes(stream)
        for literal in ("ready", "-n", "a.*b", "last"):
            self.assertEqual(self.invoke("bash", script, literal, path.name), b"")
        for literal in ("read", "r.*y", "aXXb", "missing"):
            self.assertEqual(self.invoke("bash", script, literal, path.name, status=1), b"")
        for args in [(), ("ready",), ("", path.name), ("a\nb", path.name), ("x", "missing"), ("x", ".")]:
            self.assertEqual(self.invoke("bash", script, *args, status=2, diagnostic=b"usage"), b"")

        # Damage only the checksum, after the producer has emitted the matching record.
        broken = bytearray(stream)
        broken[-8] ^= 1
        path.write_bytes(broken)
        for literal in ("ready", "missing"):
            for flags in [(), ("-e",)]:
                self.assertEqual(
                    self.invoke("bash", *flags, script, literal, path.name, status=2, diagnostic=b"gzip=1"), b""
                )
        path.write_bytes(gzip.compress(b"", mtime=0))
        self.assertEqual(self.invoke("bash", "-e", script, "absent", path.name, status=1), b"")
        stream = gzip.compress(b"first\n", mtime=0) + gzip.compress(b"ready\n", mtime=0)
        path.write_bytes(stream)
        self.assertEqual(self.invoke("bash", "-e", script, "ready", path.name), b"")
        path.write_bytes(stream[:-3])
        self.assertEqual(self.invoke("bash", "-e", script, "first", path.name, status=2, diagnostic=b"gzip=1"), b"")
        path.write_bytes(gzip.compress(b"ready\n", mtime=0))
        grep = self.root / "grep"
        grep.write_text("#!/bin/sh\ncat > /dev/null\nexit 17\n", encoding="utf-8")
        grep.chmod(0o700)
        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        self.assertEqual(self.invoke("bash", script, "ready", path.name, status=2, diagnostic=b"grep=17"), b"")

    def test_published_records(self) -> None:
        script = SKILLS / "bash-script-generator-current/scripts/publish-records.sh"
        self.invoke("bash", "-n", script)
        source = self.root / "-input records.gz"
        folder = self.root / "-reports *\n"
        folder.mkdir()
        target = folder / "result"
        command = ("bash", "-eu", script, source.name, target.relative_to(self.root))
        stream = gzip.compress(b"z\nA\nz\n-a\nlast", mtime=0)
        source.write_bytes(stream)
        for _ in range(2):
            self.assertEqual(self.invoke(*command), b"")
            self.assertEqual(target.read_bytes(), b"-a\nA\nlast\nz\n")
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            self.assertEqual(list(folder.iterdir()), [target])

        # An empty successful input must replace the old report, unlike an invalid archive.
        source.write_bytes(gzip.compress(b"", mtime=0))
        self.invoke(*command)
        self.assertEqual(target.read_bytes(), b"")
        target.write_bytes(b"previous\n")
        prior = target.stat().st_ino

        def unchanged() -> None:
            self.assertEqual(list(folder.iterdir()), [target])
            self.assertEqual(target.read_bytes(), b"previous\n")
            self.assertEqual(target.stat().st_ino, prior)

        damaged = bytearray(stream)
        damaged[-8] ^= 1
        source.write_bytes(damaged)
        for flags in [(), ("-eu",)]:
            self.assertEqual(self.invoke("bash", *flags, *command[2:], status=2, diagnostic=b"gzip=1, sort=0"), b"")
            unchanged()

        source.write_bytes(stream)
        alias = self.root / "alias"
        alias.hardlink_to(source)
        link = self.root / "link"
        link.symlink_to(target)
        for invalid in [source, alias, link, folder]:
            self.invoke(*command[:-1], invalid, status=2, diagnostic=b"usage")
            unchanged()
            self.assertEqual(source.read_bytes(), stream)
            self.assertTrue(link.is_symlink())

        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        for name, body, code, message in [
            ("sort", "cat\nexit 17", 2, b"sort=17"),
            ("mv", "exit 31", 2, None),
            ("mv", 'kill -TERM "$PPID"\nexit 1', 143, None),
        ]:
            with self.subTest(stage=name, expected=code):
                stub = self.root / name
                stub.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
                stub.chmod(0o700)
                self.assertEqual(self.invoke(*command, status=code, diagnostic=message), b"")
                unchanged()
                stub.unlink()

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


class InfrastructureExample(Replay):
    """Check plan changes against an independent, local-only starting state."""

    def test_terraform(self) -> None:
        self.replay(
            "terraform",
            "https://releases.hashicorp.com/terraform/1.17.3/terraform_1.17.3_linux_amd64.zip",
            "c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510",
        )

    def test_opentofu(self) -> None:
        self.replay(
            "tofu",
            "https://github.com/opentofu/opentofu/releases/download/v1.13.12/tofu_1.13.12_linux_amd64.zip",
            "8b3aaaedb04ee0744419d9af85b19f86f7c2e9573c1624bb6cadd3d7ed4634db",
        )

    def check_validation(self) -> None:
        sample = SKILLS / "terraform-validator-current/references/sample"
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            folder = Path(temp)
            prefix = (self.tool, f"-chdir={folder}")
            config = folder / "main.tf"
            config.write_text("terraform {}\n", encoding="utf-8")
            self.invoke(*prefix, "init", "-backend=false", "-input=false")
            self.invoke(*prefix, "plan", "-input=false", "-detailed-exitcode")
            shutil.copyfile(sample / "main.tf", config)
            self.invoke(*prefix, "fmt", "-check")
            self.assertTrue(json.loads(self.invoke(*prefix, "validate", "-json"))["valid"])
            allocation = json.loads((sample / "example.tfvars.json").read_bytes())["allocation"]
            self.assertEqual(allocation, {"capacity": 10, "replicas": 3, "per_pod": 2})
            whole = "Use nonnegative whole numbers for every allocation field."
            cases: list[tuple[float | None, int, int | None, str | None]] = [
                (3, 2, 4, None),
                (0, 2, 10, None),
                (5, 2, 0, "No spare capacity remains."),
                (6, 2, None, "Requested units exceed capacity."),
                (1.5, 2, None, whole),
                (None, 2, None, whole),
                (3, 0, None, "Each pod must reserve at least one unit."),
            ]
            for index, (replicas, units, remaining, message) in enumerate(cases):
                with self.subTest(replicas=replicas, per_pod=units):
                    values = dict(allocation, replicas=replicas, per_pod=units)
                    self.check_allocation(folder / f"case-{index}.plan", values, remaining, message)
            self.assertFalse((folder / "terraform.tfstate").exists())
            config.write_text('output "bad" { value = var.undeclared }\n', encoding="utf-8")
            invalid = json.loads(self.invoke(*prefix, "validate", "-json", status=1))
            self.assertFalse(invalid["valid"])
            self.assertGreater(invalid["error_count"], 0)

    def check_allocation(
        self, plan: Path, allocation: dict[str, float | None], remaining: int | None, message: str | None
    ) -> None:
        folder = plan.parent
        inputs = folder / "case.tfvars.json"
        inputs.write_text(json.dumps({"allocation": allocation}), encoding="utf-8")
        status = 1 if remaining is None else 2
        prefix = (self.tool, f"-chdir={folder}")
        stream = self.invoke(
            *prefix,
            "plan",
            "-input=false",
            "-json",
            "-detailed-exitcode",
            f"-var-file={inputs.name}",
            f"-out={plan.name}",
            status=status,
        )
        events = [json.loads(line) for line in stream.splitlines()]
        diagnostics = [event["diagnostic"] for event in events if event["type"] == "diagnostic"]
        if message is None:
            self.assertEqual(diagnostics, [])
        else:
            self.assertEqual([item["severity"] for item in diagnostics], ["error" if status == 1 else "warning"])
            self.assertEqual(diagnostics[0]["detail"].splitlines()[0], message)
        if status == 2:
            values = json.loads(self.invoke(*prefix, "show", "-json", plan.name))["planned_values"]
            self.assertEqual(values["outputs"]["remaining"]["value"], remaining)
            self.assertFalse(values.get("root_module", {}).get("resources"))

    def seed_state(self) -> None:
        # Only this fixed fixture is applied. No project files are present yet.
        seed = self.root / "seed.tf"
        seed.write_text(
            """resource "terraform_data" "service" {
  for_each = {
    api    = { enabled = true,  replicas = 0, tier = "fast" }
    batch  = { enabled = false, replicas = 0, tier = "standard" }
    worker = { enabled = true,  replicas = 1, tier = "standard" }
  }
  input = {
    project  = "demo"
    enabled  = each.value.enabled
    replicas = each.value.replicas
    tags     = tomap({ owner = "shared", tier = each.value.tier })
  }
}
""",
            encoding="utf-8",
        )
        self.invoke(self.tool, "init", "-backend=false", "-input=false")
        self.invoke(self.tool, "plan", "-input=false", "-out=seed.plan")
        self.invoke(self.tool, "apply", "-input=false", "seed.plan")
        seed.unlink()

    def plan(self, inputs: dict[str, object], *, moves: dict[str, str] | None = None) -> dict[str, list[str]]:
        (self.root / "inputs.tfvars.json").write_text(json.dumps(inputs), encoding="utf-8")
        self.invoke(self.tool, "plan", "-input=false", "-var-file=inputs.tfvars.json", "-out=review.plan")
        changes = json.loads(self.invoke(self.tool, "show", "-json", "review.plan"))["resource_changes"]
        actions = {entry["address"]: entry["change"]["actions"] for entry in changes}
        self.assertEqual(len(actions), len(changes), "Duplicate resource address in plan")
        previous = {entry["address"]: entry["previous_address"] for entry in changes if "previous_address" in entry}
        self.assertEqual(previous, moves or {})
        return actions

    def replay(self, member: str, url: str, digest: str) -> None:
        self.tool = install(self.root, url, digest, member)
        self.env.update(CHECKPOINT_DISABLE="1", TF_IN_AUTOMATION="1")
        self.check_validation()
        self.seed_state()
        refs = SKILLS / "terraform-generator-current/references"
        sample = refs / "sample"
        for filename in ("main.tf", "settings.tftest.hcl"):
            shutil.copyfile(sample / filename, self.root / filename)
        self.invoke(self.tool, "fmt", "-check")
        self.invoke(self.tool, "validate")
        self.assertIn(b"4 passed, 0 failed", self.invoke(self.tool, "test", "-no-color"))
        inputs = json.loads((sample / "sample.tfvars.json").read_bytes())
        api = 'terraform_data.service["api"]'
        batch = 'terraform_data.service["batch"]'
        worker = 'terraform_data.service["worker"]'
        renamed = 'terraform_data.service["renamed"]'
        unchanged = {key: ["no-op"] for key in (api, batch, worker)}
        self.assertEqual(self.plan(inputs), unchanged)
        services = inputs["services"]
        inserted = {"a-new": {}, **services}
        self.assertEqual(
            self.plan(dict(inputs, services=inserted)), {**unchanged, 'terraform_data.service["a-new"]': ["create"]}
        )
        disabled = {**services, "worker": {"enabled": False}}
        self.assertEqual(self.plan(dict(inputs, services=disabled)), {**unchanged, worker: ["update"]})
        services["renamed"] = services.pop("api")
        self.assertEqual(self.plan(inputs), {**unchanged, api: ["delete"], renamed: ["create"]})
        guide = (refs / "plan.md").read_text(encoding="utf-8")
        (move,) = re.findall(r"```hcl\n(.*?)```", guide, re.DOTALL)
        (self.root / "move.tf").write_text(move, encoding="utf-8")
        self.assertEqual(self.plan(inputs, moves={renamed: api}), {key: ["no-op"] for key in (renamed, batch, worker)})


class NativeExamples(Replay):
    def test_shellcheck(self) -> None:
        tool = install(
            self.root,
            "https://github.com/koalaman/shellcheck/releases/download/v0.12.0/shellcheck-v0.12.0.linux.x86_64.tar.xz",
            "28827970d4166f58329182a0593f506ea54b40e34f18414ff43392baff9dc754",
            "shellcheck-v0.12.0/shellcheck",
        )
        for path in (
            "bash-script-generator-current/scripts/count-lines.sh",
            "bash-script-generator-current/scripts/publish-records.sh",
            "bash-script-validator-current/scripts/has-record.sh",
        ):
            self.invoke(tool, "--norc", "-s", "bash", SKILLS / path)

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
        self.invoke(tool, "test", "rules", SKILLS / "promql-validator-current/references/sample/join.yml")

    def start_loki(self) -> int:
        tool = install(
            self.root,
            "https://github.com/grafana/loki/releases/download/v3.7.11/loki-linux-amd64.zip",
            "85063c20203a7c1f24c2eaab3b057ae088a849118a1ee7828351785ce195af79",
            "loki-linux-amd64",
        )
        config = """
auth_enabled: false
analytics: {reporting_enabled: false}
server:
  http_listen_address: 127.0.0.1
  grpc_listen_address: 127.0.0.1
  http_listen_port: 0
  grpc_listen_port: 0
common:
  instance_addr: 127.0.0.1
  path_prefix: ./data
  storage:
    filesystem: {chunks_directory: ./data/chunks, rules_directory: ./data/rules}
  replication_factor: 1
  ring: {kvstore: {store: inmemory}}
schema_config:
  configs:
    - from: 2020-10-24
      store: tsdb
      object_store: filesystem
      schema: v13
      index: {prefix: index_, period: 24h}
"""
        (self.root / "loki.yaml").write_text(config, encoding="utf-8")
        log = self.root / "server.log"
        with log.open("wb") as output:
            server = subprocess.Popen(
                [
                    "setpriv",
                    "--pdeathsig",
                    "KILL",
                    "prlimit",
                    "--cpu=60",
                    "--fsize=67108864",
                    "--",
                    tool,
                    "-config.file=loki.yaml",
                ],
                cwd=self.root,
                env={**self.env, "GOMEMLIMIT": "256MiB"},
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
            )
            self.addCleanup(self.stop_loki, server)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            if server.poll() is not None:
                self.fail(f"Loki exited during startup with status {server.returncode}")
            with log.open("rb") as stream:
                match = re.search(rb"http=127\.0\.0\.1:(\d+) grpc=127\.0\.0\.1:\d+\s", stream.read(65536))
            if match:
                port = int(match[1])
                status, _ = self.loki_request(port, "/ready")
                if status == 200:
                    return port
                self.assertEqual(status, 503)
            time.sleep(0.25)
        self.fail("Loki did not become ready within 40 seconds")

    @staticmethod
    def stop_loki(server: subprocess.Popen[bytes]) -> None:
        server.terminate()
        try:
            server.wait(timeout=6)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)

    def loki_request(self, port: int, path: str, body: bytes | None = None) -> tuple[int, bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.request("GET" if body is None else "POST", path, body, {"Content-Type": "application/json"})
            with connection.getresponse() as response:
                data = response.read(1048577)
                self.assertLessEqual(len(data), 1048576)
                return response.status, data
        finally:
            connection.close()

    def test_loki_metrics(self) -> None:
        inputs = SKILLS / "logql-generator-current/references"
        events = (inputs / "events.txt").read_text(encoding="utf-8").splitlines()
        queries = (inputs / "queries.logql").read_text(encoding="utf-8").splitlines()[3:]
        port = self.start_loki()
        base = time.time_ns() - 920_000_000_000

        def stamp(offset: int) -> str:
            return str(base + offset * 1_000_000_000)

        slow = '{"response":{"status":503},"latency":"900ms"}'
        medium = '{"response":{"status":500},"latency":"200ms"}'
        fast = '{"response":{"status":200},"latency":"100ms"}'
        values = [[stamp(i), line] for i, line in enumerate(events, -len(events))]
        streams = [
            {
                "stream": {"app": "api", "region": "east"},
                "values": [[stamp(-301), slow], *values, [stamp(598), medium], [stamp(599), fast]],
            },
            {"stream": {"app": "api", "region": "west"}, "values": [[stamp(301), slow]]},
            {"stream": {"app": "other"}, "values": [[stamp(-1), slow]]},
        ]
        status, _ = self.loki_request(port, "/loki/api/v1/push", json.dumps({"streams": streams}).encode())
        self.assertEqual(status, 204)
        # Published example, then a five-minute window spanning two regions, then an empty window.
        for offset, expected in [(0, (2.0, 0.3)), (600, (2.0, 0.4)), (901, (None, None))]:
            for query, value in zip(queries, expected, strict=True):
                with self.subTest(offset=offset, query=query):
                    params = urlencode({"query": query, "time": stamp(offset)})
                    status, payload = self.loki_request(port, "/loki/api/v1/query?" + params)
                    self.assertEqual(status, 200)
                    result = json.loads(payload)
                    self.assertEqual(result["status"], "success")
                    data = result["data"]
                    self.assertEqual(data["resultType"], "vector")
                    samples = data["result"]
                    if value is None:
                        self.assertEqual(samples, [])
                    else:
                        self.assertEqual(len(samples), 1)
                        self.assertEqual(samples[0]["metric"], {"app": "api"})
                        self.assertAlmostEqual(float(samples[0]["value"][1]), value)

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
        fixtures = (
            (SKILLS / "helm-generator-current/references/sample", self.check_render),
            (SKILLS / "helm-validator-current/references/routing", self.check_routing),
        )
        for version, digest in HELM.items():
            with self.subTest(version=version):
                tool = install(
                    self.root, f"https://get.helm.sh/helm-v{version}-linux-amd64.tar.gz", digest, "linux-amd64/helm"
                )
                for chart, check in fixtures:
                    with self.subTest(chart=chart.name):
                        self.invoke(tool, "lint", "--strict", chart)
                        self.invoke(tool, "package", chart)
                        archive = self.root / f"{chart.name}-0.1.0.tgz"
                        with tarfile.open(archive) as bundle:
                            self.assertCountEqual(
                                bundle.getnames(),
                                [p.relative_to(chart.parent).as_posix() for p in chart.rglob("*") if p.is_file()],
                            )
                        for source in (chart, archive):
                            check(tool, source)
                        archive.unlink()

    def check_routing(self, tool: Path, chart: Path) -> None:
        def render(release: str, *args: str) -> tuple[dict[str, Any], dict[str, Any]]:
            raw = self.invoke(tool, "template", release, chart, *args)
            resources = list(yaml.safe_load_all(raw))
            self.assertCountEqual([doc["kind"] for doc in resources], ["Deployment", "Service"])
            by_kind = {doc["kind"]: doc for doc in resources}
            return by_kind["Deployment"], by_kind["Service"]

        current, service = render("blue")
        other, peer = render("green")
        upgraded, updated = render(
            "blue", "--is-upgrade", "--set-string", "imageTag=2.0", "--set", "containerPort=9090"
        )
        for before, after in ((current, upgraded), (service, updated)):
            self.assertEqual(before["metadata"]["name"], after["metadata"]["name"])
            self.assertEqual(before["spec"]["selector"], after["spec"]["selector"])
        self.assertNotEqual(service["metadata"]["name"], peer["metadata"]["name"])
        self.assertNotEqual(current["metadata"]["name"], other["metadata"]["name"])
        for deployment, endpoint, neighbor, version, port in [
            (current, service, other, "1.0", 8080),
            (other, peer, current, "1.0", 8080),
            (upgraded, updated, other, "2.0", 9090),
        ]:
            template = deployment["spec"]["template"]
            labels = template["metadata"]["labels"]
            self.assertEqual(labels["app.kubernetes.io/version"], version)
            foreign = neighbor["spec"]["template"]["metadata"]["labels"]
            for selector in (deployment["spec"]["selector"]["matchLabels"], endpoint["spec"]["selector"]):
                self.assertTrue(selector)
                self.assertLessEqual(selector.items(), labels.items())
                self.assertFalse(selector.items() <= foreign.items())
            (listener,) = endpoint["spec"]["ports"]
            self.assertEqual(listener["port"], 80)
            (container,) = template["spec"]["containers"]
            self.assertEqual(container["image"], f"example.invalid/api:{version}")
            matches = [
                entry["containerPort"]
                for entry in container["ports"]
                if entry["name"] == listener["targetPort"] and entry["protocol"] == listener["protocol"]
            ]
            self.assertEqual(matches, [port])
        self.invoke(tool, "template", "blue", chart, "--set", "containerPort=65536", status=1, diagnostic=b"schema")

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
    if len(sys.argv) >= 3 and sys.argv[1] == "--installed":
        SKILLS = Path(sys.argv[2]).resolve(strict=True) / "included/improved/skills"
        del sys.argv[1:3]
    unittest.main()
