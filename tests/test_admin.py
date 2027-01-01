from datetime import date
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from django.apps import apps
from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils.translation import override

from django_metrika.audience import Audience
from django_metrika.models import DailyCount, DailyIPCount
from django_metrika.security import RequestMonitor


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

    def test_request_rates_are_superuser_only_and_ignore_traffic_filters(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "security.sqlite3"
            monitor = RequestMonitor(path)
            try:
                monitor.record("192.0.2.7", 404)
            finally:
                monitor.close()
            config = settings.DJANGO_METRIKA | {
                "COUNT_UNIQUE_IPS": True,
                "STORE_IP_ADDRESSES": True,
                "SECURITY_DB": path,
            }
            with self.settings(DJANGO_METRIKA=config):
                self.client.force_login(self.viewer)
                with patch("django_metrika.admin.snapshot") as snapshot:
                    page = self.client.get(self.url)
                    snapshot.assert_not_called()
                    self.assertNotContains(page, "192.0.2.7")
                self.client.force_login(self.root)
                with override("ru"):
                    page = self.client.get(self.url, {"status": "200", "rate_page": "1"})
                self.assertContains(page, "Активность IP за последние 5 минут")
                self.assertContains(page, "192.0.2.7")
                self.assertEqual(page.context["security"]["rows"][0]["errors4"], 1)

    def test_consistent_totals_and_no_self_counting(self):
        self.client.force_login(self.viewer)
        self.assertContains(self.client.get(reverse("admin:index")), self.url)
        response = self.client.get(self.url)
        report = response.context["report"]
        self.assertEqual(report["total"], 15)
        self.assertEqual([row["date"].day for row in report["days"]], list(range(9, 16)))
        self.assertContains(response, '<svg width="100%" height="180">', count=7)
        self.assertNotContains(response, "2026-01-01")
        self.assertIsNone(report["days"][2]["current"])
        self.assertEqual(report["days"][-1]["current"], 7)
        self.assertEqual(report["groups"][0]["rows"][0]["key"], "detail")
        self.assertAlmostEqual(report["groups"][0]["rows"][0]["share"], 100 * 10 / 15)
        for group in report["groups"]:
            self.assertEqual(sum(r["count"] for r in group["rows"]), 15)
        self.assertEqual(DailyCount.objects.count(), 5)

    def test_presets_include_today_and_keep_filters_across_year_boundary(self):
        self.client.force_login(self.viewer)
        page = self.client.get(self.url, {"route": "detail", "end": "2026-01-14"})
        self.assertFalse(page.context["report"]["partial"])
        self.assertEqual(page.context["report"]["total"], 3)
        presets = list(page.context["filters"].presets())
        self.assertEqual(len(presets), 3)
        for (_, query), length in zip(presets, (1, 7, 30)):
            report = self.client.get(f"{self.url}?{query}").context["report"]
            self.assertEqual(report["end"], date(2026, 1, 15))
            self.assertEqual(len(report["days"]), length)
            self.assertEqual(report["total"], 7 if length == 1 else 10)
            self.assertTrue(report["partial"])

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
            day=date(2026, 1, 9),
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
        self.assertContains(
            self.client.get(self.url, {"status": 404, "route": "list"}), "No traffic recorded"
        )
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
        self.assertEqual(response.context["report"]["total"], 10)

    def test_audience_chart_and_ranking(self):
        self.client.force_login(self.viewer)
        for day, digest, audience in [
            (9, b"a", Audience.BOT),
            (14, b"a", Audience.HUMAN),
            (14, b"b", Audience.BOT),
            (14, b"c", Audience.UNCLASSIFIED),
        ]:
            DailyIPCount.objects.create(
                bucket=DailyCount.objects.get(day=date(2026, 1, day)),
                digest=digest * 32,
                audience=audience,
            )
        with self.settings(DJANGO_METRIKA={"COUNT_UNIQUE_IPS": True}), override("ru"):
            page = self.client.get(self.url, {"metric": "bots"})
            self.assertContains(page, "Уникальные IP по дням · Боты")
            self.assertContains(page, '<select name="metric"')
            self.assertContains(page, '<option value="bots" selected>')
            self.assertNotContains(page, "metrika-metrics")
            self.assertContains(page, "сумма долей может превышать 100%.")
            self.assertNotContains(page, "<small>Человек</small>")
            self.assertContains(page, "<small>Бот</small>")
            self.assertTrue(all("metric=bots" in q for _, q in page.context["filters"].presets()))
            report = page.context["report"]
            self.assertEqual(report["total"], 1)
            self.assertIsNone(report["days"][0]["current"])
            self.assertEqual(report["days"][-2]["current"], 1)
            self.assertEqual(report["ips"]["ranking"]["chart"]["total"], 1)
            for group in report["groups"]:
                self.assertEqual(len(group["rows"]), 1)
                self.assertEqual(group["rows"][0]["count"], 1)
                self.assertEqual(group["rows"][0]["share"], 100)
            page = self.client.get(self.url, {"metric": "humans"})
            report = page.context["report"]
            self.assertNotContains(page, "<small>Бот</small>")
            self.assertEqual(report["total"], 1)
            self.assertEqual(report["ips"]["ranking"]["chart"]["total"], 2)
            self.assertEqual(report["days"][0]["current"], 1)
            self.assertEqual(report["days"][-2]["current"], 1)
            self.assertEqual([r["share"] for r in report["groups"][0]["rows"]], [100, 100])
            page = self.client.get(self.url, {"metric": "bots", "route": "list"})
            self.assertEqual(page.context["report"]["total"], 1)
            page = self.client.get(self.url, {"metric": "humans", "route": "list"})
            self.assertEqual(page.context["report"]["total"], 0)
            self.assertNotContains(page, 'id="metrika-ips"')
            page = self.client.get(self.url)
            self.assertContains(page, "Люди: <strong>1</strong>")
            self.assertContains(page, "Боты: <strong>1</strong>")
            self.assertContains(page, "без разделения на группы: 1")

    def test_page_metric_filters_before_sorting_counting_and_pagination(self):
        from django_metrika.models import DailyPageCount

        bucket = DailyCount.objects.get(route="detail", status=200)
        for i in range(13):
            digest = bytes([i]) * 32
            DailyIPCount.objects.create(
                bucket=bucket, digest=digest, audience=Audience.HUMAN if i < 2 else Audience.BOT
            )
            DailyPageCount.objects.create(
                bucket=bucket, digest=digest, path="/blog/" if i < 2 else f"/bot/{i}/"
            )
        DailyPageCount.objects.create(bucket=bucket, digest=bytes(32), path="/home/", count=9)
        DailyPageCount.objects.create(bucket=bucket, digest=b"", path="/unknown/", count=20)
        self.client.force_login(self.viewer)
        config = dict(
            settings.DJANGO_METRIKA, PAGE_ROUTES=["catalog:detail"], COUNT_UNIQUE_IPS=True
        )
        with self.settings(DJANGO_METRIKA=config):
            page = self.client.get(self.url, {"metric": "humans", "ip_page": 2})
            self.assertNotContains(page, "/bot/")
            self.assertNotContains(page, "/unknown/")
            report = page.context["report"]
            self.assertEqual(report["total"], 2)
            self.assertEqual(
                [(r["path"], r["share"]) for r in report["pages"]],
                [("/blog/", 100), ("/home/", 50)],
            )
            self.assertIsNone(report["ips"]["ranking"]["previous"])
            page = self.client.get(self.url, {"metric": "bots"})
            self.assertNotContains(page, "/blog/")
            self.assertContains(page, "metric=bots&amp;ip_page=2#metrika-ips")
            self.assertEqual(page.context["report"]["total"], 11)
            page = self.client.get(self.url, {"metric": "ips"})
            self.assertEqual(page.context["report"]["pages"][0]["path"], "/blog/")
            self.assertNotContains(page, "/unknown/")
            page = self.client.get(self.url, {"metric": "invalid"})
            self.assertIn("metric", page.context["filters"].errors)
        with self.settings(DJANGO_METRIKA={}):
            page = self.client.get(self.url, {"metric": "bots"})
            self.assertNotContains(page, 'name="metric"')
            self.assertEqual(page.context["report"]["total"], 15)

    def test_unique_ips_and_ranks_follow_filters_and_hide_address_keys(self):
        self.client.force_login(self.viewer)
        digest = b"x" * 32
        for day, count in [(8, 2), (9, 3), (14, 1)]:
            bucket = DailyCount.objects.get(day=date(2026, 1, day))
            DailyIPCount.objects.create(bucket=bucket, digest=digest, count=count)
        for i in range(10):
            DailyIPCount.objects.create(
                bucket=DailyCount.objects.get(day=date(2026, 1, 8)), digest=bytes([i]) * 32
            )
        with self.settings(DJANGO_METRIKA={"COUNT_UNIQUE_IPS": True}), override("ru"):
            period = {"start": "2026-01-08", "end": "2026-01-14", "metric": "ips"}
            page = self.client.get(self.url, period)
            self.assertContains(page, "Уникальные IP по дням")
            self.assertContains(page, "IP №1<")
            self.assertContains(
                self.client.get(self.url, {**period, "metric": "traffic"}),
                "Открытий с данными об IP: 16 из 20",
            )
            self.assertNotContains(page, digest.decode())
            self.assertNotContains(page, digest.hex())
            report = page.context["report"]
            self.assertEqual(report["total"], 11)
            self.assertEqual(report["ips"]["unique_ips"], 11)
            ranking = report["ips"]["ranking"]
            top = ranking["rows"][0]
            self.assertEqual((top["label"], top["visits"], top["share"]), ("IP №1", 6, 37.5))
            # The opens cell must remain a number even without the latest stylesheet.
            self.assertContains(page, '<td class="metrika-number">6</td>')
            self.assertContains(page, '<td class="metrika-number">37,5%</td>', html=True)
            chart = ranking["chart"]
            self.assertEqual(chart["total"], 16)
            self.assertEqual(chart["slices"][0]["color"], top["color"])
            self.assertEqual(chart["slices"][-1]["name"], "Другие IP")
            self.assertEqual(chart["slices"][-1]["count"], 5)
            self.assertAlmostEqual(sum(row["share"] for row in chart["slices"]), 100)
            self.assertNotContains(page, "Регион")
            self.assertEqual(report["days"][0]["current"], 11)
            self.assertIsNone(report["days"][2]["current"])
            second = self.client.get(self.url, {**period, "ip_page": 2})
            self.assertContains(second, "IP №11")
            self.assertNotContains(second, "IP №1<")
            self.assertEqual(second.context["report"]["ips"]["ranking"]["chart"], chart)
            filtered = self.client.get(self.url, {"route": "list", "method": "POST", "ip_page": 99})
            ips = filtered.context["report"]["ips"]
            self.assertEqual(ips["unique_ips"], 1)
            self.assertEqual(ips["ranking"]["chart"]["total"], 3)
            self.assertEqual(ips["ranking"]["rows"][0]["share"], 100)
            old = self.client.get(self.url, {"start": "2026-01-01", "end": "2026-01-01"})
            self.assertContains(old, "Уникальные IP: <strong>—</strong>")
            self.assertNotContains(old, "IP №1")

    def test_full_addresses_require_both_opt_in_and_superuser(self):
        for day, address in [(9, None), (15, "2001:db8::10")]:
            DailyIPCount.objects.create(
                bucket=DailyCount.objects.get(day=date(2026, 1, day)),
                digest=b"a" * 32,
                address=address,
            )
        config = {"COUNT_UNIQUE_IPS": True, "STORE_IP_ADDRESSES": True}
        with self.settings(DJANGO_METRIKA=config), override("ru"):
            self.client.force_login(self.root)
            page = self.client.get(self.url)
            self.assertContains(page, "IP-адрес")
            self.assertContains(page, "<title>2001:db8::10: 2 · 100,0%")
            self.assertNotContains(page, "IP №")
            self.assertEqual(
                page.context["report"]["ips"]["ranking"]["rows"][0]["label"], "2001:db8::10"
            )
            old = self.client.get(self.url, {"route": "list"})
            self.assertContains(old, "Адрес не записан")
            self.assertNotContains(old, "2001:db8::10")
            self.client.force_login(self.viewer)
            page = self.client.get(self.url, {"show_addresses": "true"})
            self.assertNotContains(page, "2001:db8::10")
            self.assertContains(page, "<title>IP №1: 2 · 100,0%")
        with self.settings(DJANGO_METRIKA={"COUNT_UNIQUE_IPS": True}):
            self.client.force_login(self.root)
            self.assertNotContains(self.client.get(self.url), "2001:db8::10")

    @skipUnless(find_spec("maxminddb"), "Requires countries extra")
    def test_country_shares_use_all_filtered_ips_once_and_never_expose_addresses_to_staff(self):
        codes = ["DE", "DE", "DE", "FR", "CA", "JP", "BR", "AU", "NO", "BE", "IT"]
        records = {
            f"192.0.2.{i}": {"country": {"iso_code": code, "names": {"en": code}}}
            for i, code in enumerate(codes, 1)
        }
        records["192.0.2.1"]["country"]["names"]["ru"] = "Германия"
        for i in [2, 3]:
            records[f"192.0.2.{i}"] = records["192.0.2.1"]
        records["192.0.2.1"]["subdivisions"] = [
            {"names": {"en": "Bavaria", "ru": "Бавария"}},
            {"names": {"en": "District"}},
        ]
        records["192.0.2.11"]["subdivisions"] = [{"names": {"en": "Lazio"}}]
        records["192.0.2.10"]["city"] = {"names": {"en": "City only"}}
        for i in range(1, 13):
            DailyIPCount.objects.create(
                bucket=DailyCount.objects.get(day=date(2026, 1, 14)),
                digest=bytes([i]) * 32,
                address=f"192.0.2.{i}" if i < 12 else None,
                count=i,
            )
        DailyIPCount.objects.create(
            bucket=DailyCount.objects.get(day=date(2026, 1, 9)),
            digest=bytes([1]) * 32,
            address="192.0.2.1",
            count=50,
            audience=Audience.BOT,
        )
        config = {
            "COUNT_UNIQUE_IPS": True,
            "STORE_IP_ADDRESSES": True,
            "DBIP_COUNTRY_PATH": "test.mmdb",
        }
        with (
            self.settings(DJANGO_METRIKA=config),
            override("ru"),
            patch("maxminddb.open_database") as db,
        ):
            db.return_value.__enter__.return_value.get.side_effect = records.get
            self.client.force_login(self.root)
            page = self.client.get(self.url)
            self.assertContains(page, "Уникальные IP по странам")
            self.assertContains(page, "<small>Бот</small>")
            self.assertContains(page, "flags.svg#DE")
            self.assertContains(page, "Германия")
            self.assertContains(page, "25,0%")
            ranking = page.context["report"]["ips"]["ranking"]
            self.assertContains(page, "Регион")
            self.assertContains(page, "Бавария")
            self.assertContains(page, "Lazio")
            self.assertNotContains(page, "City only")
            self.assertNotContains(page, "District")
            self.assertEqual(ranking["rows"][0]["country"]["region"], "Бавария")
            self.assertEqual(ranking["chart"]["total"], 128)
            self.assertEqual(ranking["chart"]["slices"][0]["name"], "192.0.2.1")
            self.assertEqual(ranking["chart"]["slices"][0]["count"], 51)
            self.assertAlmostEqual(ranking["chart"]["slices"][0]["share"], 100 * 51 / 128)
            self.assertEqual(db.return_value.__enter__.return_value.get.call_count, 11)
            geo = ranking["countries"]
            self.assertEqual(geo["total"], 12)
            self.assertEqual(geo["slices"][0]["count"], 3)
            self.assertEqual(geo["slices"][-1]["name"], "Не определена")
            self.assertEqual(sum(r["count"] for r in geo["rest"]), 3)
            self.assertAlmostEqual(sum(r["share"] for r in geo["slices"]), 100)
            bots = self.client.get(self.url, {"metric": "bots"})
            group = bots.context["report"]["ips"]["ranking"]
            self.assertEqual(group["chart"]["total"], 51)
            self.assertEqual(group["countries"]["total"], 1)
            self.assertEqual(len(group["rows"]), 1)
            self.assertNotContains(bots, "Lazio")
            next_page = self.client.get(self.url, {"ip_page": 2})
            self.assertEqual(
                next_page.context["report"]["ips"]["ranking"]["chart"], ranking["chart"]
            )
            self.client.force_login(self.viewer)
            second = self.client.get(self.url, {"ip_page": 2, "metric": "ips"})
            self.assertNotContains(second, "192.0.2.")
            self.assertContains(second, "IP №11")
            self.assertContains(second, "<title>IP №1: 51 · 39,8%")
            self.assertEqual(second.context["report"]["ips"]["ranking"]["countries"], geo)
            filtered = self.client.get(self.url, {"route": "list"})
            single = filtered.context["report"]["ips"]["ranking"]["countries"]
            self.assertEqual(single["total"], 1)
            self.assertEqual(single["slices"][0]["share"], 100)

    def test_unavailable_country_database_keeps_ip_report_usable(self):
        DailyIPCount.objects.create(
            bucket=DailyCount.objects.get(day=date(2026, 1, 14)),
            digest=b"x" * 32,
            address="192.0.2.1",
        )
        self.client.force_login(self.root)
        config = {
            "COUNT_UNIQUE_IPS": True,
            "STORE_IP_ADDRESSES": True,
            "DBIP_COUNTRY_PATH": "missing.mmdb",
        }
        with self.settings(DJANGO_METRIKA=config):
            page = self.client.get(self.url)
            self.assertContains(page, "Country data is unavailable")
            self.assertNotContains(page, "Region")
            self.assertContains(page, "<title>192.0.2.1: 1 · 100.0%")
            self.assertContains(page, "192.0.2.1")
            self.assertNotContains(page, "missing.mmdb")

    def test_page_table(self):
        from django_metrika.models import DailyPageCount

        bucket = DailyCount.objects.get(route="detail", status=200)
        DailyPageCount.objects.create(bucket=bucket, path="/ru/blog/example/", digest=b"x", count=2)
        self.client.force_login(self.viewer)
        config = dict(
            settings.DJANGO_METRIKA, PAGE_ROUTES=["catalog:detail"], COUNT_UNIQUE_IPS=True
        )
        with self.settings(DJANGO_METRIKA=config), override("ru"):
            response = self.client.get(self.url, {"route": "detail", "status": "200"})
            self.assertContains(response, "Страницы")
            self.assertContains(response, 'href="/ru/blog/example/"')
            self.assertContains(response, "66,7%")
            self.assertEqual(response.context["report"]["pages"][0]["unique_ips"], 1)

    def test_page_pagination_keeps_filters_and_denominator(self):
        from django_metrika.models import DailyPageCount

        bucket = DailyCount.objects.get(route="detail", status=200)
        bucket.count = 25
        bucket.save()
        for i in range(21):
            DailyPageCount.objects.create(bucket=bucket, path=f"/post/{i:02}/", digest=b"")
        self.client.force_login(self.viewer)
        config = dict(settings.DJANGO_METRIKA, PAGE_ROUTES=["catalog:detail"])
        with self.settings(DJANGO_METRIKA=config):
            response = self.client.get(self.url, {"route": "detail", "status": "200", "page": "2"})
            self.assertContains(response, 'href="/post/20/"')
            self.assertNotContains(response, 'href="/post/19/"')
            self.assertContains(response, "route=detail&amp;status=200&amp;page=1#metrika-pages")
            self.assertEqual(response.context["report"]["pages"][0]["share"], 4)
