from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import router
from django.utils.translation import gettext as _

from django_metrika.conf import get_config
from django_metrika.models import DailyCount
from django_metrika.rules import utc_day


class Command(BaseCommand):
    @property
    def help(self):
        return _("Remove daily counters outside the configured UTC retention window.")

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help=_("Only count expired rows."))

    def handle(self, *args, **options):
        cutoff = utc_day() - timedelta(days=get_config().retention_days - 1)
        using = router.db_for_write(DailyCount)
        expired = DailyCount.objects.using(using).filter(day__lt=cutoff)
        if options["dry_run"]:
            return _("Rows to delete before %(cutoff)s: %(count)d.") % {
                "count": expired.count(),
                "cutoff": cutoff,
            }
        removed = 0
        while ids := list(expired.values_list("pk", flat=True)[:500]):
            _total, deleted = expired.filter(pk__in=ids).delete()
            removed += deleted.get(DailyCount._meta.label, 0)
        return _("Rows deleted before %(cutoff)s: %(count)d.") % {
            "count": removed,
            "cutoff": cutoff,
        }
