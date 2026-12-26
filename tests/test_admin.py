from datetime import date
from unittest import skipUnless
from unittest.mock import patch

from django.apps import apps
from django.test import TestCase
from django.urls import reverse
from django.utils.translation import override

from django_metrika.models import DailyCount


@skipUnless(apps.is_installed("django.contrib.admin"), "Requires tests.admin_settings")
class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import Permission, User

        cls.url = reverse("admin:django_metrika_dailycount_changelist")
        cls.viewer = User.objects.create_user(username="viewer", is_staff=True)
        cls.viewer.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="django_metrika", codename="view_dailycount"
            )
        )
        cls.staff = User.objects.create_user(username="other", is_staff=True)
        cls.member = User.objects.create_user(username="member")
        cls.root = User.objects.create_superuser(username="root")
        for day, route, method, status, count in [
            (1, "list", "GET", 200, 8),
            (8, "list", "GET", 200, 12),
            (9, "list", "POST", 201, 5),
            (14, "detail", "GET", 200, 3),
            (15, "detail", "GET", 404, 7),
        ]:
            DailyCount.objects.create(
                day=date(2026, 1, day),
                route=route,
                method=method,
                status=status,
                content_type="text/html",
                count=count,
            )

    def setUp(self):
        clock = patch("django_metrika.admin.utc_day", return_value=date(2026, 1, 15))
        clock.start()
        self.addCleanup(clock.stop)

    def test_staff_permission_required_on_both_sites(self):
        for url in (self.url, reverse("custom:django_metrika_dailycount_changelist")):
            self.client.logout()
            self.assertEqual(self.client.get(url).status_code, 302)
            for user, status in (
                (self.member, 302),
                (self.staff, 403),
                (self.viewer, 200),
                (self.root, 200),
            ):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, status)
        self.assertEqual(self.client.post(self.url).status_code, 405)
        for suffix in ("add/", "1/change/", "1/delete/", "1/history/"):
            self.assertEqual(self.client.get(self.url + suffix).status_code, 404)

    def test_consistent_totals_and_no_self_counting(self):
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(reverse("admin:index")), self.url)
        response = self.client.get(self.url)
        report = response.context["report"]
        self.assertEqual(report["total"], 20)
        self.assertEqual([row["date"].day for row in report["days"]], list(range(8, 15)))
        self.assertContains(response, '<svg width="100%" height="180">', count=7)
        self.assertNotContains(response, "2026-01-01")
        self.assertIsNone(report["days"][2]["current"])
        self.assertEqual(report["groups"][0]["rows"][0], {"key": "list", "count": 17, "share": 85})
        for group in report["groups"]:
            self.assertEqual(sum(r["count"] for r in group["rows"]), 20)
        self.assertEqual(DailyCount.objects.count(), 5)

    def test_custom_site_cannot_expose_report_to_nonstaff_with_permission(self):
        from .admin_urls import custom_site

        self.member.user_permissions.set(self.viewer.user_permissions.all())
        self.client.force_login(self.member)
        url = reverse("custom:django_metrika_dailycount_changelist")
        with patch.object(custom_site, "has_permission", return_value=True):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_report_is_private_and_revocation_applies_on_next_request(self):
        self.client.force_login(self.viewer)
        response = self.client.get(self.url)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertIn("private", response.headers["Cache-Control"])
        self.viewer.user_permissions.clear()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.head(self.url).status_code, 403)

    def test_route_labels_are_escaped(self):
        DailyCount.objects.create(
            day=date(2026, 1, 8),
            route="<example>",
            method="GET",
            status=200,
            content_type="text/html",
        )
        self.client.force_login(self.viewer)
        response = self.client.get(self.url)
        self.assertContains(response, "&lt;example&gt;")
        self.assertNotContains(response, "<example>")

    def test_filters_apply_to_all_sections(self):
        self.client.force_login(self.viewer)
        response = self.client.get(
            self.url,
            {
                "start": "2026-01-08",
                "end": "2026-01-14",
                "method": "GET",
                "route": "list",
                "status": "200",
                "content_type": "text/html",
            },
        )
        report = response.context["report"]
        self.assertEqual(report["total"], 12)
        for group in report["groups"]:
            self.assertEqual(group["rows"][0]["share"], 100)
        self.assertContains(response, "route=list")
        self.assertContains(response, "method=GET")

    def test_empty_invalid_partial_and_translation(self):
        self.client.force_login(self.root)
        for params in (
            {"start": "2026-01-15", "end": "2026-01-01"},
            {"start": "0001-01-01"},
            {"method": "OTHER"},
            {"end": "2026-01-16"},
        ):
            result = self.client.get(self.url, params)
            self.assertIsNone(result.context["report"])
            self.assertTrue(result.context["filters"].errors)
        self.assertContains(self.client.get(self.url, {"status": 404}), "No traffic recorded")
        with override("ru"):
            self.assertContains(self.client.get(reverse("admin:index")), "Посещаемость")
            overview = self.client.get(self.url)
            self.assertContains(overview, "Всего за период:")
            self.assertContains(overview, "Посещаемость по дням")
            self.assertContains(overview, ">Посещаемость</th>", count=5)
            response = self.client.get(self.url, {"start": "2026-01-15", "end": "2026-01-15"})
            self.assertContains(response, "Посещаемость")
            self.assertContains(response, "Текущий день")
            report = response.context["report"]
            self.assertEqual(report["total"], 7)
            self.assertTrue(report["partial"])
        with override("en"):
            overview = self.client.get(self.url)
            self.assertContains(overview, "Daily traffic")
            self.assertContains(overview, "Period total:")
            self.assertNotContains(overview, "Посещаемость")

    def test_collection_disabled_keeps_historical_filters(self):
        self.client.force_login(self.viewer)
        with self.settings(DJANGO_METRIKA={"ENABLED": False}):
            response = self.client.get(self.url, {"route": "detail"})
        self.assertContains(response, "Collection is off")
        self.assertEqual(response.context["report"]["total"], 3)
