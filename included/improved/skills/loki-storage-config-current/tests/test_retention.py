"""Check explicit global log retention through the maintained Loki command."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GENERATOR = Path(__file__).resolve().parents[1] / "scripts" / "generate_config.py"
PROFILES = (
    ("monolithic", "filesystem", "30d"),
    ("simple-scalable", "s3", "90d"),
    ("microservices", "s3", "180d"),
)


class RetentionTests(unittest.TestCase):
    def test_explicit_and_default_periods(self) -> None:
        for mode, storage, default in PROFILES:
            for days, expected in ((None, default), (0, "0s"), (17, "17d")):
                with self.subTest(mode=mode, days=days), tempfile.TemporaryDirectory() as work:
                    config = Path(work) / "loki.yaml"
                    command = [
                        sys.executable,
                        str(GENERATOR),
                        "--mode",
                        mode,
                        "--storage",
                        storage,
                        "--output",
                        str(config),
                    ]
                    if days is not None:
                        command.extend(("--retention-days", str(days)))
                    subprocess.run(command, capture_output=True, check=True, timeout=15)
                    text = config.read_text(encoding="utf-8")
                    self.assertIn(f"\n  retention_period: {expected}\n", text)
                    self.assertIn(f"\n  delete_request_store: {storage}", text)
                    if mode != "monolithic":
                        self.assertIn("\nfrontend:\n", text)
                        self.assertIn("\n  query_timeout: 5m\n", text)

    def test_legacy_database_option_preserves_the_storage_backend(self) -> None:
        for mode, storage, _ in PROFILES:
            for database in ("boltdb", "sqlite"):
                with self.subTest(mode=mode, database=database), tempfile.TemporaryDirectory() as work:
                    config = Path(work) / "loki.yaml"
                    subprocess.run(
                        [
                            sys.executable,
                            str(GENERATOR),
                            "--mode",
                            mode,
                            "--storage",
                            storage,
                            "--delete-request-store",
                            database,
                            "--output",
                            str(config),
                        ],
                        capture_output=True,
                        check=True,
                        timeout=15,
                    )
                    body = config.read_text(encoding="utf-8")
                    self.assertIn(f"\n  delete_request_store: {storage}", body)
                    self.assertIn(f"\n  delete_request_store_db_type: {database}\n", body)

    def test_negative_retention_fails_before_writing(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            config = Path(work) / "loki.yaml"
            result = subprocess.run(
                [
                    sys.executable,
                    str(GENERATOR),
                    "--mode",
                    "monolithic",
                    "--storage",
                    "filesystem",
                    "--retention-days",
                    "-1",
                    "--output",
                    str(config),
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("Retention days must be a nonnegative integer", result.stderr)
            self.assertFalse(config.exists())


if __name__ == "__main__":
    unittest.main()
