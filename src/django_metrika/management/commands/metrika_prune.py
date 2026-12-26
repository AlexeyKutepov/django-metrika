from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import router

from django_metrika.conf import get_config
from django_metrika.models import DailyCount
from django_metrika.rules import utc_day


class Command(BaseCommand):
    help = "Remove daily counters outside the configured UTC retention window."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only count expired rows.")

    def handle(self, *args, **options):
        cutoff = utc_day() - timedelta(days=get_config().retention_days - 1)
        using = router.db_for_write(DailyCount)
        expired = DailyCount.objects.using(using).filter(day__lt=cutoff)
        if options["dry_run"]:
            return f"Would delete {expired.count()} rows before {cutoff}."
        removed = 0
        while ids := list(expired.values_list("pk", flat=True)[:500]):
            removed += expired.filter(pk__in=ids).delete()[0]
        return f"Deleted {removed} rows before {cutoff}."
