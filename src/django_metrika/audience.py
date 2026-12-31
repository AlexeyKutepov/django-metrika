"""Estimate the source of eligible requests without retaining request headers."""

import re
from enum import IntEnum


class Audience(IntEnum):
    # MAX across matching buckets gives browser traffic priority on shared IPs.
    UNCLASSIFIED = 0  # Before collection of this signal.
    BOT = 1
    HUMAN = 2


_AUTOMATION = re.compile(
    r"bot\b|crawler|spider|slurp|headlesschrome|phantomjs|facebookexternalhit|"
    r"googleother|google-inspectiontool|google-extended|yandeximages|applebot-extended|"
    r"chatgpt-user|claude-user|perplexity-user|anthropic-ai|censysinspect|pingdom|"
    r"\b(?:curl|wget|python-requests|python-urllib|python-httpx|aiohttp|scrapy|"
    r"go-http-client|libwww-perl|java|apache-httpclient|node-fetch|postmanruntime)\b",
    re.IGNORECASE | re.ASCII,
)


def classify(request, content_type):
    meta = request.META
    agent = (meta.get("HTTP_USER_AGENT") or "")[:1024].strip()
    if not agent or _AUTOMATION.search(agent):
        return Audience.BOT

    # Browser navigation hints aren't expected on API calls. Older browsers
    # may omit Fetch Metadata, so never rely on a single missing header.
    accept = (meta.get("HTTP_ACCEPT") or "").lower()
    if (
        content_type in {"text/html", "application/xhtml+xml"}
        and not meta.get("HTTP_ACCEPT_LANGUAGE")
        and not meta.get("HTTP_SEC_FETCH_MODE")
        and not meta.get("HTTP_SEC_FETCH_DEST")
        and "text/html" not in accept
        and "application/xhtml+xml" not in accept
    ):
        return Audience.BOT
    return Audience.HUMAN
