"""Filters and presentation data for the admin report."""

from datetime import date, timedelta
from urllib.parse import urlencode

from django import forms
from django.utils.translation import gettext_lazy as _

from . import reports
from .models import DailyCount

DAY = timedelta(days=1)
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
        data.setdefault("start", (today - 7 * DAY).isoformat())
        data.setdefault("end", (today - DAY).isoformat())
        super().__init__(data)
        self.today = today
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
            if start - date.min < end - start + DAY:
                raise forms.ValidationError(_("The previous period falls outside the date range."))
        return data

    def presets(self):
        filters = {field: self.data[field] for field, _label in BREAKDOWNS if self.data.get(field)}
        for label, days in ((_("Today"), 1), (_("Last 7 days"), 7), (_("Last 30 days"), 30)):
            end = self.today if days == 1 else self.today - DAY
            start = end - (days - 1) * DAY
            yield label, urlencode(dict(filters, start=start, end=end))


def report_data(filters):
    """Dates in the UI are inclusive; reports.totals uses an exclusive end."""
    data = filters.cleaned_data
    start, end = data["start"], data["end"] + DAY
    length = (end - start).days
    previous = start - length * DAY
    selected = {name: [data[field]] for field, name in FILTER_NAMES.items() if data[field]}
    series = reports.totals(start=previous, end=end, **selected)
    counts = {row["day"]: row["total"] for row in series}
    peak = max(counts.values(), default=0) or 1
    days = []
    for i in range(length):
        current_day = start + i * DAY
        prior_day = previous + i * DAY
        current, prior = counts.get(current_day), counts.get(prior_day)
        days.append(
            {
                "date": current_day,
                "previous_date": prior_day,
                "current": current,
                "prior": prior,
                "height": round(100 * (current or 0) / peak, 3),
                "prior_height": round(100 * (prior or 0) / peak, 3),
                "x": i * 10,
            }
        )

    total = sum(row["current"] or 0 for row in days)
    before = sum(row["prior"] or 0 for row in days)
    groups = []
    if total:
        for field, label in BREAKDOWNS:
            rows = reports.totals(start=start, end=end, group_by=(field,), **selected)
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
        "previous_start": previous,
        "previous_end": start - DAY,
        "days": days,
        "chart_width": length * 10,
        "peak": peak,
        "total": total,
        "before": before,
        "change": 100 * (total - before) / before if before and total else None,
        "groups": groups,
    }
