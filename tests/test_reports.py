from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils.translation import override

from django_metrika.apps import check_settings
from django_metrika.management.commands.metrika_prune import Command
from django_metrika.models import DailyCount
from django_metrika.reports import totals


class ReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for day, method, count in [(1, "GET", 2), (2, "GET", 3), (2, "POST", 4), (3, "GET", 5)]:
            DailyCount.objects.create(
                day=date(2026, 1, day),
                route="home",
                method=method,
                status=200,
                content_type="text/html",
                count=count,
            )

    def test_exclusive_end_and_filters(self):
        period = {"start": date(2026, 1, 1), "end": date(2026, 1, 3)}
        self.assertEqual(
            totals(**period, group_by=("route", "status"), methods=["GET"]),
            [{"route": "home", "status": 200, "total": 5}],
        )
        self.assertEqual(totals(**period)[1]["total"], 7)
        self.assertEqual(totals(**period, statuses=[]), [])
        with self.assertRaises(ValueError):
            totals(**period, group_by=("route__contains",))

    @override_settings(DJANGO_METRIKA={"ENABLED": True, "ROUTES": []})
    def test_errors_follow_the_active_language(self):
        for language, config_text, api_text in (
            ("ru", "ROUTES должен быть списком", "Дата start"),
            ("en", "ROUTES must be a list", "Expected dates"),
        ):
            with override(language):
                self.assertIn(config_text, check_settings(None)[0].msg)
                with self.assertRaisesMessage(ValueError, api_text):
                    totals(start=None, end=None)

    @override_settings(DJANGO_METRIKA={"RETENTION_DAYS": 2})
    @patch(
        "django_metrika.management.commands.metrika_prune.utc_day", return_value=date(2026, 1, 3)
    )
    def test_prune_help_and_result_follow_the_active_language(self, clock):
        command = Command()
        with override("ru"):
            help_text = command.create_parser("manage.py", "metrika_prune").format_help()
            self.assertIn("Удалить дневные", help_text)
            self.assertIn("Только подсчитать", help_text)
            output = StringIO()
            call_command(command, "--dry-run", stdout=output)
            self.assertIn("Строк к удалению до 2026-01-02: 1.", output.getvalue())
            call_command(command, stdout=output)
            self.assertIn("Удалено строк до 2026-01-02: 1.", output.getvalue())
        with override("en"):
            self.assertIn("Remove daily counters", command.help)

    @override_settings(DJANGO_METRIKA={"RETENTION_DAYS": 2})
    @patch(
        "django_metrika.management.commands.metrika_prune.utc_day", return_value=date(2026, 1, 3)
    )
    def test_retention_includes_today_and_runs_when_disabled(self, _):
        output = StringIO()
        call_command("metrika_prune", "--dry-run", stdout=output)
        self.assertIn("Rows to delete before 2026-01-02: 1.", output.getvalue())
        self.assertEqual(DailyCount.objects.count(), 4)
        for _ in range(2):
            call_command("metrika_prune", stdout=output)
        self.assertEqual(sorted(DailyCount.objects.values_list("count", flat=True)), [3, 4, 5])
