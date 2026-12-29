import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from django.test import Client, SimpleTestCase

from django_metrika.security import RequestMonitor, snapshot

from .test_collection import PAGES


class RequestRateTests(SimpleTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "security" / "rates.sqlite3"
        self.monitor = RequestMonitor(self.path)
        self.addCleanup(self.monitor.close)
        factory = patch("django_metrika.middleware.RequestMonitor", return_value=self.monitor)
        factory.start()
        self.addCleanup(factory.stop)
        self.clock = patch("django_metrika.security.current_second", return_value=1000)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)

    def test_shared_workers_window_boundaries_and_peak(self):
        peer = "2001:db8::1"
        other = RequestMonitor(self.path)
        self.addCleanup(other.close)
        for _ in range(5):
            self.monitor.record(peer, 404)
            other.record(peer, 200)
        self.now.return_value = 1060
        self.monitor.record(peer, 503)
        report = snapshot(self.path, 1)
        self.assertEqual(report["flagged"], 1)
        self.assertEqual(
            report["rows"][0],
            {
                "ip": peer,
                "hits": 11,
                "peak": 10,
                "recent": 1,
                "errors4": 5,
                "errors5": 1,
                "span": 60,
                "age": 0,
                "flagged": 1,
            },
        )
        self.now.return_value = 1300
        report = snapshot(self.path, 1)
        self.assertEqual((report["hits"], report["flagged"]), (1, 0))
        self.assertEqual(report["rows"][0]["age"], 240)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM request_rates").fetchone()[0], 1)

    def test_sustained_load_errors_and_paging(self):
        for second in range(60):
            self.now.return_value = 1000 + second
            for _ in range(2):
                self.monitor.record("192.0.2.1", 200)
            if second < 20:
                self.monitor.record("192.0.2.2", 403)
            self.monitor.record(f"192.0.2.{second + 3}", 200)
        report = snapshot(self.path, "invalid")
        self.assertEqual((report["total"], report["flagged"]), (62, 2))
        self.assertEqual([r["ip"] for r in report["rows"][:2]], ["192.0.2.1", "192.0.2.2"])
        self.assertEqual(report["next"], 2)
        self.assertEqual(len(snapshot(self.path, 4)["rows"]), 2)
        self.assertEqual(snapshot(self.path, 99)["previous"], 4)

    @skipUnless(sqlite3.sqlite_version_info >= (3, 35), "SQLite RETURNING required")
    def test_burst_warning_is_throttled_and_contains_no_ip(self):
        with self.assertLogs("django_metrika.security", "WARNING") as logs:
            for _ in range(25):
                self.monitor.record("192.0.2.1", 200)
        self.assertEqual(len(logs.output), 1)
        self.assertNotIn("192.0.2.1", str(logs.output))

    async def test_async_policy_runs_before_security_storage(self):
        config = PAGES | {
            "POLICY": "tests.test_collection.allowed",
            "COUNT_UNIQUE_IPS": True,
            "STORE_IP_ADDRESSES": True,
            "SECURITY_DB": self.path,
        }
        with self.settings(
            DJANGO_METRIKA=config, MIDDLEWARE=["django_metrika.middleware.RequestRateMiddleware"]
        ):
            await self.async_client.get("/v1/0/")
            self.assertFalse(self.path.exists())
            await self.async_client.get("/v1/0/", headers={"X-Test-Allowed": "yes"})
            self.assertEqual(snapshot(self.path, 1)["rows"][0]["errors4"], 1)

    def test_404_is_counted_once_with_normalized_address(self):
        config = PAGES | {
            "COUNT_UNIQUE_IPS": True,
            "STORE_IP_ADDRESSES": True,
            "SECURITY_DB": self.path,
        }
        with self.settings(
            DJANGO_METRIKA=config, MIDDLEWARE=["django_metrika.middleware.RequestRateMiddleware"]
        ):
            client = Client()
            client.get("/missing/?private=value", REMOTE_ADDR="::ffff:192.0.2.11")
            client.get("/missing/", REMOTE_ADDR="invalid")
            self.assertEqual(snapshot(self.path, 1)["rows"][0]["ip"], "192.0.2.11")
            self.assertEqual(snapshot(self.path, 1)["hits"], 1)

    def test_unavailable_database_preserves_response_and_redacts_logs(self):
        config = PAGES | {
            "COUNT_UNIQUE_IPS": True,
            "STORE_IP_ADDRESSES": True,
            "SECURITY_DB": self.path,
        }
        with self.settings(
            DJANGO_METRIKA=config, MIDDLEWARE=["django_metrika.middleware.RequestRateMiddleware"]
        ):
            with (
                patch("django_metrika.security._connect", side_effect=OSError("private")),
                self.assertLogs("django_metrika", "WARNING") as logs,
            ):
                client = Client()
                for _ in range(2):
                    self.assertEqual(client.get("/items/").status_code, 200)
                self.assertEqual(snapshot(self.path, 1), {"unavailable": True})
            self.assertEqual(len(logs.output), 1)
            self.assertNotIn("private", str(logs.output))
