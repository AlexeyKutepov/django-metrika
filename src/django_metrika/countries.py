"""Local DB-IP lookups for the admin report, never on the collection path."""

import re
from collections import Counter

from django.utils.translation import get_language
from django.utils.translation import gettext as _

COLORS = ("#35779c", "#199488", "#dc8148", "#886ac1", "#c55276", "#72a547")


def _country(reader, address, language):
    if address:
        country = (reader.get(address) or {}).get("country") or {}
        code = country.get("iso_code")
        if isinstance(code, str) and re.fullmatch("[A-Z]{2}", code) and code != "ZZ":
            names = country.get("names") or {}
            return code, names.get(language) or names.get("en") or code
    return "", _("Unknown country")


def _chart(counts, names):
    total = sum(counts.values())
    unknown = counts.pop("", 0)
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))

    def row(code, count):
        return {"code": code, "name": names[code], "count": count, "share": 100 * count / total}

    slices = [
        {**row(country, count), "color": color} for (country, count), color in zip(ordered, COLORS)
    ]
    rest = [row(country, count) for country, count in ordered[len(COLORS) :]]
    if rest:
        other = row("", sum(item["count"] for item in rest))
        slices.append({**other, "name": _("Other countries"), "color": "#897363"})
    if unknown:
        slices.append({**row("", unknown), "color": "#89949e"})
    offset = 0
    for item in slices:
        item["offset"] = -offset
        offset += item["share"]
    return {"total": total, "slices": slices, "rest": rest}


def country_page(path, ranking, offset, limit, show_addresses):
    """Stream distinct IPs once, retaining only this page and one count per country."""
    try:
        import maxminddb
    except ImportError:
        return None

    language = (get_language() or "en").split("-")[0]
    counts = Counter()
    names = {"": _("Unknown country")}
    rows = []
    try:
        with maxminddb.open_database(str(path)) as reader:
            for index, (address, visits) in enumerate(ranking.iterator()):
                code, name = _country(reader, address, language)
                counts[code] += 1
                names[code] = name
                if offset <= index < offset + limit:
                    label = address if show_addresses else index + 1
                    rows.append((label, visits, {"code": code, "name": name}))
    except (OSError, maxminddb.InvalidDatabaseError):
        return None
    return rows, _chart(counts, names)
