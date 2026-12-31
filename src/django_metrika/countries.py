"""Local DB-IP lookups for the admin report, never on the collection path."""

import re
from collections import Counter

from django.utils.translation import get_language
from django.utils.translation import gettext as _

from .charts import COLORS, distribution


def _country(record, language):
    country = record.get("country") or {}
    code = country.get("iso_code")
    if isinstance(code, str) and re.fullmatch("[A-Z]{2}", code) and code != "ZZ":
        names = country.get("names") or {}
        return code, names.get(language) or names.get("en") or code
    return "", _("Unknown country")


def _region(record, language):
    # First administrative level only. A city is not a substitute for a region.
    regions = record.get("subdivisions")
    if isinstance(regions, list) and regions and isinstance(regions[0], dict):
        names = regions[0].get("names")
        if isinstance(names, dict):
            name = names.get(language) or names.get("en")
            if isinstance(name, str) and name.strip():
                return name.strip()
    return None


def _chart(counts, names):
    total = sum(counts.values())
    unknown = counts.pop("", 0)
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))

    rows = [{"code": code, "name": names[code], "count": count} for code, count in ordered]
    chart = distribution(
        rows,
        total,
        _("Other countries"),
        unknown={"code": "", "name": names[""], "count": unknown} if unknown else None,
    )
    chart["rest"] = [{**row, "share": 100 * row["count"] / total} for row in rows[len(COLORS) :]]
    return chart


def country_page(path, ranking, offset, limit, show_addresses):
    """Stream once; retain just the leaders, current page and country aggregates."""
    try:
        import maxminddb
    except ImportError:
        return None

    language = (get_language() or "en").split("-")[0]
    counts = Counter()
    names = {"": _("Unknown country")}
    rows = []
    leaders = []
    total = 0
    has_regions = False
    try:
        with maxminddb.open_database(str(path)) as reader:
            for index, (address, visits, audience) in enumerate(ranking.iterator()):
                total += visits
                label = address if show_addresses else index + 1
                if index < len(COLORS):
                    leaders.append((label, visits))
                record = (reader.get(address) or {}) if address else {}
                code, name = _country(record, language)
                counts[code] += 1
                names[code] = name
                visible = offset <= index < offset + limit
                region = _region(record, language) if visible or not has_regions else None
                has_regions = has_regions or bool(region)
                if visible:
                    country = {"code": code, "name": name}
                    if region:
                        country["region"] = region
                    rows.append((label, visits, country, audience))
    except (OSError, maxminddb.InvalidDatabaseError):
        return None
    return rows, _chart(counts, names), has_regions, leaders, total
