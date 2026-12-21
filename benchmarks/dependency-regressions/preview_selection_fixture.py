"""Run a selected Playwright journey against an owned loopback service. No real app or browser required."""

import json
import os
import secrets
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

# Expected health probes, permitted writes and whether the runner should succeed.
# On rotation the first successful operation replaces the application instance.
CASES = {
    "ready": (1, 1, True),
    "other-instance": (1, 0, False),
    "wrong-app": (1, 0, False),
    "warming": (1, 0, False),
    "redirect": (1, 0, False),
    "unavailable": (1, 0, False),
    "malformed": (1, 0, False),
    "missing-id": (0, 0, False),
    "different-origin": (0, 0, False),
    "rotated": (2, 1, False),
}

JOURNEY = """const { test, expect } = require(MODULE);
test.beforeEach(async ({ request }) => {
  const change = await request.post('/cart');
  expect(change.status()).toBe(201);
});
for (const item of ITEMS) {
  test('cart ' + item, async ({ request }) => {
    const view = await request.get('/cart');
    expect(await view.json()).toEqual({ saved: true });
  });
}
"""


def exercise(root: Path, node: Path, case: str, guarded: bool, selection: str) -> dict:
    events: list[str] = []
    instance = secrets.token_hex(16)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body):
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Content-Type", "application/json")
            if code == 302:
                self.send_header("Location", "/replacement")
            if self.path == "/health/ready":
                self.send_header("Set-Cookie", "probe=1; Path=/")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/cart":
                events.append("read")
                self.send(200, {"saved": "write" in events})
                return
            events.append("health" if self.path == "/health/ready" else "unexpected")
            data = {"application": "preview", "ready": True, "instance": instance}
            if self.path == "/replacement":
                self.send(200, data)
                return
            if case == "other-instance" or (case == "rotated" and "write" in events):
                data["instance"] = "previous"
            if case == "wrong-app":
                data["application"] = "other"
            if case == "warming":
                data["ready"] = False
            status = {"redirect": 302, "unavailable": 503}.get(case, 200)
            self.send(status, b"{" if case == "malformed" else data)

        def do_POST(self):
            clean = self.path == "/cart" and not self.headers.get("Cookie")
            events.append("write" if clean else "unexpected")
            self.send(201, {})

    module = "../preview-test.cjs" if guarded else "@playwright/test"
    items = ["first", "second"] if case == "rotated" else ["first"]
    with TemporaryDirectory(dir=root, prefix="case-") as work, HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        folder = Path(work)
        origin = f"http://127.0.0.1:{server.server_port}"
        env = dict(os.environ, APP_TEST_ORIGIN=origin, APP_TEST_INSTANCE=instance)
        if case == "missing-id":
            del env["APP_TEST_INSTANCE"]
        if case == "different-origin":
            env["APP_TEST_ORIGIN"] = "http://127.0.0.1:1"
        # Use the caller-supplied server path. Keep the independent health spec
        # discoverable and then deliberately select only the journey.
        (folder / "preview-health.spec.cjs").write_bytes((root / "preview-health.spec.cjs").read_bytes())
        (folder / "cart.spec.cjs").write_text(
            JOURNEY.replace("MODULE", json.dumps(module)).replace("ITEMS", json.dumps(items)), encoding="utf-8"
        )
        (folder / "playwright.config.cjs").write_text(
            "module.exports = { workers: 1, timeout: 10000, use: { baseURL: " + json.dumps(origin) + " } };",
            encoding="utf-8",
        )
        worker = threading.Thread(target=server.serve_forever, args=(0.05,))
        worker.start()
        try:
            run = subprocess.run(
                [
                    str(node),
                    str(root / "node_modules/@playwright/test/cli.js"),
                    "test",
                    *(["cart.spec.cjs"] if selection == "file" else ["--grep", "cart (first|second)$"]),
                    "--reporter=json",
                ],
                cwd=folder,
                env=env,
                capture_output=True,
                timeout=30,
                check=False,
            )
        finally:
            server.shutdown()
            worker.join(timeout=3)
            if worker.is_alive():
                raise RuntimeError("Server did not stop")
    with socket.socket() as check:
        check.settimeout(1)
        if check.connect_ex(server.server_address) == 0:
            raise RuntimeError("Listener still present")
    if len(run.stdout) + len(run.stderr) > 1024 * 1024:
        raise RuntimeError("Runner diagnostics exceeded budget")
    if run.returncode not in (0, 1) or not run.stdout:
        raise RuntimeError(run.stderr[:500].decode(errors="replace"))
    report = json.loads(run.stdout)
    if report["errors"] or [s["file"] for s in report["suites"]] != ["cart.spec.cjs"]:
        raise RuntimeError("Unexpected collection or setup result")
    specs = report["suites"][0]["specs"]
    if [spec["title"] for spec in specs] != ["cart " + item for item in items]:
        raise RuntimeError("Journey changed")
    results = [r for s in specs for test in s["tests"] for r in test["results"]]
    outcomes = [r["status"] for r in results]
    health, writes, ok = CASES[case]
    expected_events = [e for _ in range(writes) for e in ("health", "write", "read")] + ["health"] * (health - writes)
    expected_results = ["passed"] * writes + ([] if ok else ["failed"])
    guard_failure = all(
        "preview-test.cjs" in result["error"].get("stack", "") for result in results if result["status"] == "failed"
    )
    accepted = (
        events == expected_events and outcomes == expected_results and guard_failure and run.returncode == int(not ok)
    )
    return dict(case=case, events=events, outcomes=outcomes, exit=run.returncode, matches_contract=accepted)


def main():
    root = Path(__file__).parent.resolve()
    node = Path(sys.argv[1]).resolve(strict=True)
    mode = sys.argv[2]
    selection = sys.argv[3]
    if mode not in ("prior", "guarded") or selection not in ("file", "title"):
        raise ValueError("Choose prior or guarded, then file or title")
    cases = list(CASES)
    if selection == "title":
        cases.reverse()
    failures = 0
    for case in cases:
        row = exercise(root, node, case, mode == "guarded", selection)
        failures += not row["matches_contract"]
        print(json.dumps(row), flush=True)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
