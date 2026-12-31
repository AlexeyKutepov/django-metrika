"""Aggregate reports with half-open UTC date ranges."""

from datetime import date

from django.db.models import CharField, Count, Max, Q, Sum, Value
from django.utils.translation import gettext as _

from .audience import Audience
from .models import DailyCount, DailyPageCount

DIMENSIONS = frozenset({"day", "route", "method", "status", "content_type"})


def _counts(*, start, end, routes=None, methods=None, statuses=None, content_types=None):
    if type(start) is not date or type(end) is not date or start >= end:
        raise ValueError(_("Expected dates with start < end."))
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
    return counts


def _grouped(counts, group_by, **metrics):
    if not isinstance(group_by, (list, tuple)) or not group_by or set(group_by) - DIMENSIONS:
        raise ValueError(_("Expected a nonempty sequence of supported dimensions."))
    return list(counts.values(*group_by).annotate(**metrics).order_by(*group_by))


def totals(
    *, start, end, group_by=("day",), routes=None, methods=None, statuses=None, content_types=None
):
    """Return dictionaries ordered by the requested dimensions, with a `total` key."""
    counts = _counts(
        start=start,
        end=end,
        routes=routes,
        methods=methods,
        statuses=statuses,
        content_types=content_types,
    )
    return _grouped(counts, group_by, total=Sum("count"))


def ip_totals(*, start, end, group_by=None, split=False, **filters):
    """Distinct IPs and attributed requests, over the whole period or per group."""
    counts = _counts(start=start, end=end, **filters)
    metrics = {
        "unique_ips": Count("ip_counts__digest", distinct=True),
        "attributed": Sum("ip_counts__count", default=0),
    }
    if split:
        # Count overlapping sets in one snapshot. A mixed IP is human once.
        classified = Count("ip_counts__digest", distinct=True, filter=Q(ip_counts__audience__gt=0))
        human = Count(
            "ip_counts__digest", distinct=True, filter=Q(ip_counts__audience=Audience.HUMAN)
        )
        metrics.update(human_ips=human, bot_ips=classified - human)
    if group_by is None:
        return counts.aggregate(**metrics)
    return _grouped(counts, group_by, **metrics)


def _ip_ranking(*, start, end, include_addresses=False, **filters):
    """Group once per digest before pagination or local country lookup."""
    address = (
        Max("ip_counts__address") if include_addresses else Value(None, output_field=CharField())
    )
    return (
        _counts(start=start, end=end, **filters)
        .filter(ip_counts__isnull=False)
        .values("ip_counts__digest")
        .annotate(
            visits=Sum("ip_counts__count"), audience=Max("ip_counts__audience"), address=address
        )
        .values_list("address", "visits", "audience")
        .order_by("-visits", "ip_counts__digest")
    )


def page_totals(*, start, end, routes=None, methods=None, statuses=None, content_types=None):
    """Return a sliceable ranking, counting each known digest once per path."""
    buckets = _counts(
        start=start,
        end=end,
        routes=routes,
        methods=methods,
        statuses=statuses,
        content_types=content_types,
    )
    return (
        DailyPageCount.objects.filter(bucket__in=buckets)
        .values("path")
        .annotate(
            total=Sum("count"), unique_ips=Count("digest", distinct=True, filter=~Q(digest=b""))
        )
        .order_by("-total", "path")
    )
