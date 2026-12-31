"""Filters and presentation data for the admin report."""

from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.core.paginator import Paginator
from django.utils.translation import gettext_lazy as _

from . import reports
from .audience import Audience
from .charts import COLORS, OTHER_COLOR, distribution
from .countries import country_page
from .models import DailyCount

DAY = timedelta(days=1)
IP_PAGE_SIZE = 10
IP_METRICS = {
    "ips": ("unique_ips", _("Unique IPs"), _("Daily unique IPs")),
    "humans": ("human_ips", _("People"), _("Daily IPs · People")),
    "bots": ("bot_ips", _("Bots"), _("Daily IPs · Bots")),
}
AUDIENCE_LABELS = {Audience.HUMAN: _("Person"), Audience.BOT: _("Bot")}
BREAKDOWNS = (
    ("route", _("Routes")),
    ("status", _("Status codes")),
    ("method", _("Methods")),
    ("content_type", _("Content types")),
)
FILTER_NAMES = {
    "route": "routes",
    "method": "methods",
    "status": "statuses",
    "content_type": "content_types",
}


class ReportFilters(forms.Form):
    start = forms.DateField(
        label=_("From"), widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
    )
    end = forms.DateField(
        label=_("Through"), widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
    )
    route = forms.ChoiceField(label=_("Route"), required=False)
    method = forms.ChoiceField(label=_("Method"), required=False)
    status = forms.TypedChoiceField(label=_("Status"), coerce=int, required=False)
    content_type = forms.ChoiceField(label=_("Content type"), required=False)

    def __init__(self, query, today, config):
        data = query.copy()
        data.setdefault("start", (today - 6 * DAY).isoformat())
        data.setdefault("end", today.isoformat())
        super().__init__(data)
        self.today = today
        self.show_pages = bool(config.page_routes)
        self.show_ips = config.count_unique_ips
        self.country_path = config.dbip_country_path
        metric = data.get("metric")
        self.ip_chart = metric if self.show_ips and metric in IP_METRICS else None
        for field in ("start", "end"):
            self.fields[field].widget.attrs["max"] = today.isoformat()
        for field, _label in BREAKDOWNS:
            historical = DailyCount.objects.values_list(field, flat=True).distinct()
            values = sorted(getattr(config, FILTER_NAMES[field]).union(historical))
            self.fields[field].choices = [("", _("All")), *((v, v) for v in values)]

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and end:
            if end > self.today or start > end:
                raise forms.ValidationError(
                    _("Select an ordered date range ending today or earlier.")
                )
            if (end - start).days >= 366:
                raise forms.ValidationError(_("Select up to 366 days."))
        return data

    def presets(self):
        filters = {field: self.data[field] for field, _label in BREAKDOWNS if self.data.get(field)}
        if self.ip_chart:
            filters["metric"] = self.ip_chart
        for label, days in ((_("Today"), 1), (_("Last 7 days"), 7), (_("Last 30 days"), 30)):
            start = self.today - (days - 1) * DAY
            yield label, urlencode(dict(filters, start=start, end=self.today))


def _ip_page(filters, period, totals, show_addresses):
    try:
        page = int(filters.data.get("ip_page", 1))
    except ValueError:
        page = 1
    last = max(1, (totals["unique_ips"] + IP_PAGE_SIZE - 1) // IP_PAGE_SIZE)
    page = min(max(1, page), last)
    offset = (page - 1) * IP_PAGE_SIZE
    result = {
        "show_addresses": show_addresses,
        "previous": page - 1 if page > 1 else None,
        "next": page + 1 if page < last else None,
    }
    geo = None
    if filters.country_path:
        ranking = reports._ip_ranking(**period, include_addresses=True)
        geo = country_page(filters.country_path, ranking, offset, IP_PAGE_SIZE, show_addresses)
        result["countries_unavailable"] = geo is None
    if geo is not None:
        rows, result["countries"], result["has_regions"], leaders, total = geo
    else:
        ranking = reports._ip_ranking(**period, include_addresses=show_addresses)

        rows = [
            (address if show_addresses else rank, visits, None, audience)
            for rank, (address, visits, audience) in enumerate(
                ranking[offset : offset + IP_PAGE_SIZE], start=offset + 1
            )
        ]
        if offset:
            leaders = [
                (address if show_addresses else rank, visits)
                for rank, (address, visits, _) in enumerate(ranking[: len(COLORS)], start=1)
            ]
        else:
            leaders = [(label, visits) for label, visits, *_ in rows[: len(COLORS)]]
        # A concurrent write can already be visible in the ranking.
        total = max(totals["attributed"], sum(count for _, count in leaders))

    def display_label(label):
        if show_addresses:
            return label or _("Address not recorded")
        return _("IP #%(rank)s") % {"rank": label}

    result["chart"] = distribution(
        [{"name": display_label(label), "count": count} for label, count in leaders],
        total,
        _("Other IPs"),
    )
    result["rows"] = [
        {
            "label": display_label(label),
            "visits": visits,
            "country": country,
            "audience": AUDIENCE_LABELS.get(audience),
            "color": COLORS[index] if index < len(COLORS) else OTHER_COLOR,
            "share": 100 * visits / total,
        }
        for index, (label, visits, country, audience) in enumerate(rows, start=offset)
    ]
    return result


def report_data(filters, *, show_addresses=False):
    """Dates in the UI are inclusive; reports.totals uses an exclusive end."""
    data = filters.cleaned_data
    start, end = data["start"], data["end"] + DAY
    length = (end - start).days
    selected = {name: [data[field]] for field, name in FILTER_NAMES.items() if data[field]}
    period = {"start": start, "end": end, **selected}
    counts = {row["day"]: row["total"] for row in reports.totals(**period)}
    ip_totals = {}
    daily_ips = {}
    if filters.show_ips and counts:
        ip_totals = reports.ip_totals(**period, split=True)
        if ip_totals["unique_ips"]:
            ip_totals["legacy"] = (
                ip_totals["unique_ips"] - ip_totals["human_ips"] - ip_totals["bot_ips"]
            )
            daily_ips = {
                row["day"]: row
                for row in reports.ip_totals(**period, split=True, group_by=("day",))
                if row["unique_ips"]
            }
            ip_totals["ranking"] = _ip_page(filters, period, ip_totals, show_addresses)
    has_audience = bool(ip_totals.get("human_ips") or ip_totals.get("bot_ips"))
    plotted = counts
    metric_label, heading = _("Traffic"), _("Daily traffic")
    if filters.ip_chart:
        field, metric_label, heading = IP_METRICS[filters.ip_chart]
        plotted = {
            day: row[field]
            for day, row in daily_ips.items()
            if field == "unique_ips" or row["human_ips"] or row["bot_ips"]
        }
    peak = max(plotted.values(), default=0) or 1
    days = []
    for i in range(length):
        current_day = start + i * DAY
        current = plotted.get(current_day)
        ips = daily_ips.get(current_day, {})
        classified = ips.get("human_ips") or ips.get("bot_ips")
        days.append(
            {
                "date": current_day,
                "current": current,
                "traffic": counts.get(current_day),
                "unique_ips": ips.get("unique_ips"),
                "human_ips": ips["human_ips"] if classified else None,
                "bot_ips": ips["bot_ips"] if classified else None,
                "height": round(100 * (current or 0) / peak, 3),
            }
        )

    total = sum(counts.values())
    pages = None
    if filters.show_pages and total:
        pages = Paginator(reports.page_totals(**period), 20).get_page(filters.data.get("page"))
        for row in pages:
            row["share"] = 100 * row["total"] / total
    groups = []
    if total:
        for field, label in BREAKDOWNS:
            rows = reports.totals(**period, group_by=(field,))
            rows.sort(key=lambda row: -row["total"])
            # Today's counters may advance between the chart and this query.
            subtotal = sum(row["total"] for row in rows)
            groups.append(
                {
                    "field": field,
                    "label": label,
                    "column": filters.fields[field].label,
                    "rows": [
                        {
                            "key": row[field],
                            "count": row["total"],
                            "share": 100 * row["total"] / subtotal if subtotal else 0,
                        }
                        for row in rows
                    ],
                }
            )
    return {
        "start": start,
        "end": end - DAY,
        "partial": end - DAY == filters.today,
        "days": days,
        "has_audience": has_audience,
        "has_plot": bool(plotted),
        "heading": heading,
        "metric_label": metric_label,
        "peak": peak,
        "total": total,
        "pages": pages,
        "ips": ip_totals,
        "groups": groups,
    }
