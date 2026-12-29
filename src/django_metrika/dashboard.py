"""Filters and presentation data for the admin report."""

from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.utils.translation import gettext_lazy as _

from . import reports
from .charts import COLORS, OTHER_COLOR, distribution
from .countries import country_page
from .models import DailyCount

DAY = timedelta(days=1)
IP_PAGE_SIZE = 10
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
        self.show_ips = config.count_unique_ips
        self.country_path = config.dbip_country_path
        self.ip_chart = self.show_ips and data.get("metric") == "ips"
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
            filters["metric"] = "ips"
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

        def pairs(start, limit):
            visits = ranking[start : start + limit]
            return list(visits if show_addresses else enumerate(visits, start=start + 1))

        current = pairs(offset, IP_PAGE_SIZE)
        rows = [(label, count, None) for label, count in current]
        leaders = pairs(0, len(COLORS)) if offset else current[: len(COLORS)]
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
            "color": COLORS[index] if index < len(COLORS) else OTHER_COLOR,
            "share": 100 * visits / total,
        }
        for index, (label, visits, country) in enumerate(rows, start=offset)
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
        ip_totals = reports.ip_totals(**period)
        if ip_totals["unique_ips"]:
            daily_ips = {
                row["day"]: row["unique_ips"]
                for row in reports.ip_totals(**period, group_by=("day",))
                if row["unique_ips"]
            }
            ip_totals["ranking"] = _ip_page(filters, period, ip_totals, show_addresses)
    plotted = daily_ips if filters.ip_chart else counts
    peak = max(plotted.values(), default=0) or 1
    days = []
    for i in range(length):
        current_day = start + i * DAY
        current = plotted.get(current_day)
        days.append(
            {
                "date": current_day,
                "current": current,
                "traffic": counts.get(current_day),
                "unique_ips": daily_ips.get(current_day),
                "height": round(100 * (current or 0) / peak, 3),
            }
        )

    total = sum(counts.values())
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
        "peak": peak,
        "total": total,
        "ips": ip_totals,
        "groups": groups,
    }
