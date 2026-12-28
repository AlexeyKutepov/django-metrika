from dataclasses import dataclass
from datetime import date, datetime, timezone
from ipaddress import IPv6Address, ip_address

from django.utils.crypto import salted_hmac

from .conf import Config


def utc_day():
    return datetime.now(timezone.utc).date()


def client_address(request, resolver):
    value = resolver(request) if resolver else request.META.get("REMOTE_ADDR")
    if not isinstance(value, str) or "%" in value:
        return None
    try:
        address = ip_address(value)
    except ValueError:
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address


def ip_digest(address):
    # Stable across days for DISTINCT over arbitrary ranges. Domain-separate
    # the key from other uses of Django's SECRET_KEY.
    return salted_hmac("django_metrika.ip.v1", address.packed, algorithm="sha256").digest()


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
