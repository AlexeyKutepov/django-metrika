"""Aggregate reports with half-open UTC date ranges."""

from datetime import date

from django.db.models import Sum
from django.utils.translation import gettext as _

from .models import DailyCount

DIMENSIONS = frozenset({"day", "route", "method", "status", "content_type"})


def totals(
    *, start, end, group_by=("day",), routes=None, methods=None, statuses=None, content_types=None
):
    """Return dictionaries ordered by the requested dimensions, with a `total` key."""
    if type(start) is not date or type(end) is not date or start >= end:
        raise ValueError(_("Expected dates with start < end."))
    if not isinstance(group_by, (list, tuple)) or not group_by or set(group_by) - DIMENSIONS:
        raise ValueError(_("Expected a nonempty sequence of supported dimensions."))
    counts = DailyCount.objects.filter(day__gte=start, day__lt=end)
    for field, selected in (
        ("route", routes),
        ("method", methods),
        ("status", statuses),
        ("content_type", content_types),
    ):
        if selected is not None:
            if isinstance(selected, (str, bytes)):
                raise ValueError(
                    _("Expected a sequence of values for %(field)s.") % {"field": field}
                )
            counts = counts.filter(**{f"{field}__in": selected})
    return list(counts.values(*group_by).annotate(total=Sum("count")).order_by(*group_by))
