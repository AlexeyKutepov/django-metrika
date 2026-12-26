from dataclasses import dataclass
from datetime import date, datetime, timezone

from .conf import Config


def utc_day():
    return datetime.now(timezone.utc).date()


@dataclass(frozen=True)
class CounterKey:
    day: date
    route: str
    method: str
    status: int
    content_type: str


def response_key(config: Config, request, response) -> CounterKey | None:
    match = request.resolver_match
    if (
        response.streaming
        or not match
        or not match.url_name
        or getattr(match.func, "is_metrika_report", False)
        or match.view_name not in config.routes
        or request.method not in config.methods
        or response.status_code not in config.statuses
    ):
        return None
    content_type = response.get("Content-Type", "").partition(";")[0].strip().lower()
    if content_type not in config.content_types:
        return None
    key = CounterKey(utc_day(), match.view_name, request.method, response.status_code, content_type)
    if config.policy is not None and config.policy(request, response) is not True:
        return None
    return key
