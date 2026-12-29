from unittest.mock import patch

from django.core.checks import run_checks
from django.db import OperationalError
from django.test import Client, SimpleTestCase, TestCase, override_settings

from django_metrika.models import DailyCount, DailyIPCount

PAGES = {
    "ENABLED": True,
    "ROUTES": ["catalog:list", "catalog:detail", "stream", "tests.urls.page", "v1:inventory"],
    "POLICY": "all_eligible",
}


def allowed(request, response):
    return request.headers.get("X-Test-Allowed") == "yes"


def broken(request, response):
    raise ValueError("private query: " + request.GET["token"])


def choice(request, response):
    return request.COOKIES.get("choice")


class ConfigurationTests(SimpleTestCase):
    def test_invalid_configuration_fails_check(self):
        for invalid in (
            {"ROUTES": []},
            {"ROUTES": "home"},
            {"METHODS": ["get"]},
            {"STATUSES": [600]},
            {"CONTENT_TYPES": ["text/html; charset=utf-8"]},
            {"POLICY": None},
            {"POLICY": "tests.urls.inventory"},
            {"POLICY": "tests.urls.missing"},
            {"RETENTION_DAYS": True},
            {"COUNT_UNIQUE_IPS": "false"},
            {"STORE_IP_ADDRESSES": True},
            {"DBIP_COUNTRY_PATH": "dbip.mmdb"},
            {"SECURITY_DB": "rates.db"},
            {"COUNT_UNIQUE_IPS": True, "STORE_IP_ADDRESSES": True, "SECURITY_DB": "rates.db"},
            {"COUNT_UNIQUE_IPS": True, "STORE_IP_ADDRESSES": True, "DBIP_COUNTRY_PATH": True},
            {"COUNT_UNIQUE_IPS": True, "STORE_IP_ADDRESSES": "false"},
            {"IP_RESOLVER": "tests.test_collection.allowed"},
            {"ENABLE": True},
        ):
            with self.subTest(invalid=invalid), self.settings(DJANGO_METRIKA=PAGES | invalid):
                self.assertIn("django_metrika.E001", [e.id for e in run_checks()])

    def test_disabled_by_default_without_database(self):
        self.assertEqual(self.client.get("/items/").content, b"Ready")


@override_settings(DJANGO_METRIKA=PAGES)
class CollectionTests(TestCase):
    def test_cardinality_and_response_identity(self):
        self.client.cookies["id"] = "private"
        for path in ("/items/", "/items/?token=private", "/items/17/", "/items/42/", "/items/42/"):
            response = self.client.get(path, headers={"Referer": "private"})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.cookies)
        self.assertEqual(response.content, b"42")
        self.assertEqual(
            list(
                DailyCount.objects.order_by("route").values_list("route", "content_type", "count")
            ),
            [("catalog:detail", "text/html", 3), ("catalog:list", "text/html", 2)],
        )
        self.assertNotIn("private", str(list(DailyCount.objects.values())))
        self.assertFalse(DailyIPCount.objects.exists())

    def test_filtered_responses_do_not_use_database(self):
        with self.assertNumQueries(0):
            self.client.head("/items/")
            self.client.post("/items/", {"message": "secret"})
            self.client.get("/unnamed/")
            self.assertEqual(b"".join(self.client.get("/stream/").streaming_content), b"stream")
            self.client.get("/missing/")
            self.client.get("/v1/3/")

    @override_settings(DJANGO_METRIKA=PAGES | {"POLICY": "tests.test_collection.broken"})
    def test_policy_error_skips_write_and_redacts_logs(self):
        with self.assertLogs("django_metrika", "WARNING") as logs, self.assertNumQueries(0):
            result = self.client.get("/items/?token=private")
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("private", str(logs.output))

    @override_settings(DJANGO_METRIKA=PAGES | {"POLICY": "tests.test_collection.choice"})
    def test_truthy_cookie_value_is_not_explicit_policy_approval(self):
        self.client.cookies["choice"] = "declined"
        with self.assertNumQueries(0):
            self.assertEqual(self.client.get("/items/").status_code, 200)

    def test_storage_error_preserves_response(self):
        with (
            patch("django_metrika.middleware.increment", side_effect=OperationalError("private")),
            self.assertLogs("django_metrika", "WARNING") as logs,
        ):
            result = self.client.get("/items/")
        self.assertEqual(result.content, b"Ready")
        self.assertNotIn("private", str(logs.output))

    def test_missing_table_does_not_break_outer_transaction(self):
        with (
            patch.object(DailyCount._meta, "db_table", "missing_metrika_table"),
            self.assertLogs("django_metrika", "WARNING"),
        ):
            self.assertEqual(Client().get("/items/").status_code, 200)
        self.assertFalse(DailyCount.objects.exists())

    @override_settings(
        DJANGO_METRIKA={
            "ENABLED": True,
            "ROUTES": ["v1:inventory"],
            "METHODS": ["GET", "POST"],
            "STATUSES": [200, 201, 404],
            "CONTENT_TYPES": ["application/json"],
            "POLICY": "tests.test_collection.allowed",
        },
        USE_TZ=False,
    )
    async def test_async_json_with_policy_and_namespaces(self):
        headers = {"X-Test-Allowed": "yes"}
        for pk in (1, 2, 3, 0):
            await self.async_client.get(f"/v1/{pk}/", headers=headers)
        for pk in (1, 2):
            await self.async_client.post(f"/v1/{pk}/", headers=headers)
        await self.async_client.get("/v2/1/", headers=headers)
        await self.async_client.get("/v1/1/")
        await self.async_client.get("/missing/", headers=headers)
        rows = DailyCount.objects.order_by("status").values_list("status", "count")
        self.assertEqual([row async for row in rows], [(200, 3), (201, 2), (404, 1)])
