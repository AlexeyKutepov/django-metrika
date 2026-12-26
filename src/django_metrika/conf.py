import re
from collections.abc import Callable
from dataclasses import dataclass
from inspect import signature

from asgiref.sync import iscoroutinefunction
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

ROUTE_LENGTH = 255
METHOD_LENGTH = 32
MIME_LENGTH = 127
TOKEN = r"[a-z0-9!#$%&'*+.^_`|~-]+"
OPTIONS = {"ENABLED", "ROUTES", "METHODS", "STATUSES", "CONTENT_TYPES", "POLICY", "RETENTION_DAYS"}


@dataclass(frozen=True)
class Config:
    enabled: bool
    routes: frozenset[str]
    methods: frozenset[str]
    statuses: frozenset[int]
    content_types: frozenset[str]
    policy: Callable | None
    retention_days: int


def _invalid(message):
    raise ImproperlyConfigured(f"DJANGO_METRIKA: {message}")


def _policy(value, enabled):
    if value == "all_eligible" or (value is None and not enabled):
        return None
    if not isinstance(value, str) or "." not in value:
        _invalid("set POLICY to 'all_eligible' or a dotted function path.")
    try:
        policy = import_string(value)
        signature(policy).bind(None, None)
    except (ImportError, ValueError, TypeError, AttributeError):
        _invalid("POLICY must reference a function accepting (request, response).")
    if iscoroutinefunction(policy) or iscoroutinefunction(policy.__call__):
        _invalid("POLICY must be synchronous.")
    return policy


def get_config():
    options = getattr(settings, "DJANGO_METRIKA", {})
    if not isinstance(options, dict) or options.keys() - OPTIONS:
        _invalid(f"expected a dictionary with keys from {', '.join(sorted(OPTIONS))}.")
    enabled = options.get("ENABLED", False)
    days = options.get("RETENTION_DAYS", 90)
    if type(enabled) is not bool:
        _invalid("ENABLED must be a boolean.")
    if type(days) is not int or not 1 <= days <= 36500:
        _invalid("RETENTION_DAYS must be an integer from 1 to 36500.")

    def values(name, default, valid):
        items = options.get(name, default)
        if not isinstance(items, (list, tuple)) or (enabled and not items):
            _invalid(f"{name} must be a list, nonempty when enabled.")
        if not all(valid(item) for item in items):
            _invalid(f"invalid value in {name}.")
        return frozenset(items)

    return Config(
        enabled=enabled,
        routes=values(
            "ROUTES",
            [],
            lambda x: isinstance(x, str) and 0 < len(x) <= ROUTE_LENGTH and x.isprintable(),
        ),
        methods=values(
            "METHODS",
            ["GET"],
            lambda x: (
                isinstance(x, str)
                and len(x) <= METHOD_LENGTH
                and x == x.upper()
                and re.fullmatch(TOKEN, x.lower())
            ),
        ),
        statuses=values("STATUSES", [200], lambda x: type(x) is int and 100 <= x <= 599),
        content_types=values(
            "CONTENT_TYPES",
            ["text/html"],
            lambda x: (
                isinstance(x, str) and len(x) <= MIME_LENGTH and re.fullmatch(f"{TOKEN}/{TOKEN}", x)
            ),
        ),
        policy=_policy(options.get("POLICY"), enabled),
        retention_days=days,
    )
