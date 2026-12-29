"""Presentation data shared by the two distribution charts."""

COLORS = ("#35779c", "#199488", "#dc8148", "#886ac1", "#c55276", "#72a547")
OTHER_COLOR = "#897363"


def distribution(leaders, total, other_name, *, unknown=None):
    """Keep the original ranking, including ties. Unknown countries have their own slice."""
    slices = [{**item, "color": color} for item, color in zip(leaders, COLORS)]
    remaining = total - sum(item["count"] for item in slices)
    if unknown:
        remaining -= unknown["count"]
    other = None
    if remaining > 0:
        other = {"name": other_name, "count": remaining, "color": OTHER_COLOR}
        slices.append(other)
    if unknown:
        slices.append({**unknown, "color": "#89949e"})
    offset = 0
    for item in slices:
        item["share"] = 100 * item["count"] / total
        item["offset"] = -offset
        offset += item["share"]
    return {"total": total, "slices": slices, "other": other}
