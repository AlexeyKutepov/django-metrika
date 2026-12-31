from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings

from django_metrika.conf import get_config
from django_metrika.models import DailyCount, DailyPageCount
from django_metrika.reports import page_totals
from django_metrika.rules import utc_day

OPTIONS = {"ENABLED": True, "ROUTES": ["catalog:list", "catalog:detail"], "POLICY": "all_eligible"}
PAGES = dict(OPTIONS, PAGE_ROUTES=["catalog:detail"])


@override_settings(DJANGO_METRIKA=PAGES)
class PageTests(TestCase):
    @override_settings(DJANGO_METRIKA=OPTIONS)
    def test_default_off(self):
        self.client.get("/items/17/")
        self.assertFalse(DailyPageCount.objects.exists())
        self.assertEqual(DailyCount.objects.get().count, 1)

    @override_settings(DJANGO_METRIKA=dict(OPTIONS, PAGE_ROUTES=["private"]))
    def test_invalid_route(self):
        with self.assertRaises(ImproperlyConfigured):
            get_config()

    def test_paths_without_ips(self):
        self.client.get("/items/")
        self.client.get("/items/17/?token=private")
        self.client.get("/items/17/?x=2")
        self.client.post("/items/17/")
        self.client.get("/items/missing/")
        page = DailyPageCount.objects.get()
        self.assertEqual((page.path, page.count, bytes(page.digest)), ("/items/17/", 2, b""))
        self.assertEqual(
            page_totals(start=utc_day(), end=utc_day() + timedelta(days=1))[0]["unique_ips"], 0
        )
        DailyCount.objects.all().delete()
        self.assertFalse(DailyPageCount.objects.exists())

    @override_settings(DJANGO_METRIKA=dict(PAGES, COUNT_UNIQUE_IPS=True))
    def test_distinct_across_days(self):
        day = utc_day()
        with patch("django_metrika.rules.utc_day", return_value=day - timedelta(days=1)):
            self.client.get("/items/17/")
        self.client.get("/items/17/")
        self.client.get("/items/17/", REMOTE_ADDR="192.0.2.1")
        self.client.get("/items/42/", REMOTE_ADDR="invalid")
        self.assertEqual(DailyCount.objects.get(day=day).count, 3)
        period = {"start": day - timedelta(days=1), "end": day + timedelta(days=1)}
        self.assertEqual(
            list(page_totals(**period)),
            [
                {"path": "/items/17/", "total": 3, "unique_ips": 2},
                {"path": "/items/42/", "total": 1, "unique_ips": 0},
            ],
        )
        self.assertFalse(page_totals(**period, routes=["catalog:list"]).exists())
