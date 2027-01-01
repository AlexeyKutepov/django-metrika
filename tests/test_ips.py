from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings

from django_metrika import reports
from django_metrika.audience import Audience
from django_metrika.models import DailyCount, DailyIPCount

from .test_collection import PAGES

IP_SETTINGS = PAGES | {"COUNT_UNIQUE_IPS": True}
PERIOD = {"start": date(2026, 1, 1), "end": date(2026, 1, 3)}


def broken_resolver(request):
    raise ValueError(request.META["REMOTE_ADDR"])


@override_settings(DJANGO_METRIKA=IP_SETTINGS)
class IPTests(TestCase):
    def test_period_deduplicates_across_days_routes_and_notation(self):
        with patch("django_metrika.rules.utc_day", return_value=date(2026, 1, 1)):
            self.client.get("/items/", REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="192.0.2.2")
            self.client.get("/items/", REMOTE_ADDR="::ffff:192.0.2.1")
            self.client.get("/items/17/", REMOTE_ADDR="192.0.2.1")
            self.client.get("/items/", REMOTE_ADDR="2001:0db8:0::2")
        with patch("django_metrika.rules.utc_day", return_value=date(2026, 1, 2)):
            self.client.get("/items/42/", REMOTE_ADDR="2001:db8::2")
        with patch("django_metrika.rules.utc_day", return_value=PERIOD["end"]):
            self.client.get("/items/", REMOTE_ADDR="192.0.2.3")
        self.assertEqual(reports.ip_totals(**PERIOD), {"unique_ips": 2, "attributed": 5})
        scope = reports._ip_scope(reports._counts(**PERIOD), None)
        self.assertEqual([visits for _, visits, _ in reports._ip_ranking(scope)], [3, 2])
        self.assertEqual(reports.ip_totals(**PERIOD, routes=["catalog:list"])["attributed"], 3)
        self.assertEqual(reports.ip_totals(**PERIOD, statuses=[404])["unique_ips"], 0)
        days = reports.ip_totals(**PERIOD, group_by=("day",))
        self.assertEqual([d["unique_ips"] for d in days], [2, 1])
        self.assertEqual([d["total"] for d in reports.totals(**PERIOD)], [4, 1])
        self.assertEqual(DailyIPCount.objects.count(), 5)
        self.assertTrue(all(len(row.digest) == 32 for row in DailyIPCount.objects.all()))
        self.assertFalse(DailyIPCount.objects.filter(address__isnull=False).exists())

    @patch("django_metrika.rules.utc_day", return_value=PERIOD["start"])
    def test_header_signals(self, clock):
        browser = {"HTTP_USER_AGENT": "Mozilla/5.0 Chrome/132.0 Safari/537.36"}
        cases = [
            ({}, Audience.BOT),
            (browser, Audience.BOT),
            (browser | {"HTTP_ACCEPT_LANGUAGE": "ru"}, Audience.HUMAN),
            (browser | {"HTTP_SEC_FETCH_DEST": "document"}, Audience.HUMAN),
            (browser | {"HTTP_ACCEPT": "text/html,*/*"}, Audience.HUMAN),
        ]
        for agent in ("Googlebot/2.1", "GPTBot", "YandexBot", "python-requests/2.1", "curl/8"):
            cases.append(({"HTTP_USER_AGENT": agent, "HTTP_ACCEPT": "text/html"}, Audience.BOT))
        for index, (headers, expected) in enumerate(cases, 1):
            with self.subTest(headers=headers):
                response = self.client.get("/items/", REMOTE_ADDR=f"192.0.2.{index}", **headers)
                self.assertEqual(DailyIPCount.objects.latest("pk").audience, expected)
                self.assertFalse(response.cookies)
        totals = reports.ip_totals(**PERIOD, split=True)
        self.assertEqual(totals["human_ips"], 3)
        self.assertEqual(totals["bot_ips"], len(cases) - 3)

    @override_settings(DJANGO_METRIKA=IP_SETTINGS | {"CONTENT_TYPES": ["application/json"]})
    def test_api_does_not_require_browser_navigation_headers(self):
        self.client.get("/v1/1/", HTTP_USER_AGENT="ExampleMobileApp/1")
        self.assertEqual(DailyIPCount.objects.get().audience, Audience.HUMAN)

    def test_mixed_ips_follow_filters_and_never_count_twice(self):
        human = {"HTTP_USER_AGENT": "Mozilla/5.0", "HTTP_ACCEPT_LANGUAGE": "ru"}
        bot = {"HTTP_USER_AGENT": "bingbot/2.0"}
        with patch("django_metrika.rules.utc_day", return_value=PERIOD["start"]):
            self.client.get("/items/", REMOTE_ADDR="192.0.2.1", **bot)
            for headers in (bot, human, bot):
                self.client.get("/items/", REMOTE_ADDR="192.0.2.2", **headers)
            self.client.get("/items/", REMOTE_ADDR="192.0.2.3", **bot)
            bucket = DailyCount.objects.get()
            DailyIPCount.objects.create(bucket=bucket, digest=b"l" * 32)
        with patch("django_metrika.rules.utc_day", return_value=date(2026, 1, 2)):
            self.client.get("/items/17/", REMOTE_ADDR="192.0.2.1", **human)
        with self.assertNumQueries(1):
            totals = reports.ip_totals(**PERIOD, split=True)
        self.assertEqual(totals, {"unique_ips": 4, "human_ips": 2, "bot_ips": 1, "attributed": 7})
        daily = reports.ip_totals(**PERIOD, split=True, group_by=("day",))
        self.assertEqual([(d["human_ips"], d["bot_ips"]) for d in daily], [(1, 2), (1, 0)])
        self.assertEqual(
            reports.ip_totals(**PERIOD, split=True, routes=["catalog:list"])["bot_ips"], 2
        )
        self.assertEqual(reports.ip_totals(**PERIOD, split=True, statuses=[404])["bot_ips"], 0)
        self.assertEqual(DailyIPCount.objects.get(count=3).audience, Audience.HUMAN)

    def test_upgrade_row_written_by_previous_release(self):
        self.client.get("/items/")
        DailyIPCount.objects.update(audience=None)
        self.client.get("/items/", HTTP_USER_AGENT="Googlebot/2.1")
        row = DailyIPCount.objects.get()
        self.assertEqual((row.count, row.audience), (2, Audience.BOT))

    def test_address_opt_in_keeps_existing_counts_and_normalizes_both_families(self):
        self.client.get("/items/", REMOTE_ADDR="192.0.2.1")
        self.assertIsNone(DailyIPCount.objects.get().address)
        with self.settings(DJANGO_METRIKA=IP_SETTINGS | {"STORE_IP_ADDRESSES": True}):
            from django.test import Client

            client = Client()
            client.get("/items/", REMOTE_ADDR="::ffff:192.0.2.1")
            client.get("/items/", REMOTE_ADDR="2001:0db8:0::2")
            client.get("/items/", REMOTE_ADDR="invalid")
        self.assertEqual(
            dict(DailyIPCount.objects.values_list("address", "count")),
            {"192.0.2.1": 2, "2001:db8::2": 1},
        )
        self.assertEqual(DailyCount.objects.get().count, 4)

    def test_missing_and_invalid_ips_do_not_collapse_to_one_visitor(self):
        for value in ("", "unknown", "192.0.2.1, 192.0.2.2", "fe80::a%zone"):
            self.client.get("/items/", REMOTE_ADDR=value)
        self.assertFalse(DailyIPCount.objects.exists())
        self.assertEqual(DailyCount.objects.get().count, 4)

    @override_settings(
        DJANGO_METRIKA=IP_SETTINGS | {"IP_RESOLVER": "tests.test_ips.broken_resolver"}
    )
    def test_resolver_failure_redacts_ip_and_preserves_traffic(self):
        with self.assertLogs("django_metrika", "WARNING") as logs:
            response = self.client.get("/items/", REMOTE_ADDR="192.0.2.1")
        self.assertNotIn("192.0.2.1", str(logs.output))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(DailyIPCount.objects.exists())
        self.assertEqual(DailyCount.objects.get().count, 1)

    @override_settings(DJANGO_METRIKA=IP_SETTINGS | {"POLICY": "tests.test_collection.allowed"})
    def test_policy_precedes_ip_processing(self):
        with (
            patch("django_metrika.middleware.client_address") as resolver,
            patch("django_metrika.middleware.classify") as classify,
            self.assertNumQueries(0),
        ):
            self.client.get("/items/")
            self.client.get("/missing/")
            resolver.assert_not_called()
            classify.assert_not_called()

    async def test_async_repeats(self):
        for _ in range(2):
            await self.async_client.get("/items/")
        self.assertEqual((await DailyIPCount.objects.aget()).count, 2)

    def test_pruning_removes_linked_ips_and_reports_bucket_count(self):
        with patch("django_metrika.rules.utc_day", return_value=PERIOD["start"]):
            for value in ("192.0.2.1", "192.0.2.2"):
                self.client.get("/items/", REMOTE_ADDR=value)
        output = StringIO()
        with patch(
            "django_metrika.management.commands.metrika_prune.utc_day",
            return_value=date(2026, 4, 1),
        ):
            call_command("metrika_prune", "--dry-run", stdout=output)
            self.assertEqual(DailyIPCount.objects.count(), 2)
            call_command("metrika_prune", stdout=output)
        self.assertIn("Rows deleted before 2026-01-02: 1.", output.getvalue())
        self.assertFalse(DailyIPCount.objects.exists())
