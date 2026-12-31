import re
from collections.abc import Callable
from dataclasses import dataclass
from inspect import signature
from pathlib import Path

from asgiref.sync import iscoroutinefunction
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string
from django.utils.translation import gettext as _

ROUTE_LENGTH = 255
METHOD_LENGTH = 32
MIME_LENGTH = 127
TOKEN = r"[a-z0-9!#$%&'*+.^_`|~-]+"
OPTIONS = {
    "ENABLED",
    "ROUTES",
    "PAGE_ROUTES",
    "METHODS",
    "STATUSES",
    "CONTENT_TYPES",
    "POLICY",
    "RETENTION_DAYS",
    "COUNT_UNIQUE_IPS",
    "STORE_IP_ADDRESSES",
    "DBIP_COUNTRY_PATH",
    "SECURITY_DB",
    "IP_RESOLVER",
}


@dataclass(frozen=True)
class Config:
    enabled: bool
    routes: frozenset[str]
    page_routes: frozenset[str]
    methods: frozenset[str]
    statuses: frozenset[int]
    content_types: frozenset[str]
    policy: Callable | None
    retention_days: int
    count_unique_ips: bool
    store_ip_addresses: bool
    dbip_country_path: Path | None
    security_db: Path | None
    ip_resolver: Callable | None


def _invalid(message):
    raise ImproperlyConfigured(f"DJANGO_METRIKA: {message}")


def _policy(value, enabled):
    if value == "all_eligible" or (value is None and not enabled):
        return None
    if not isinstance(value, str) or "." not in value:
        _invalid(_("set POLICY to 'all_eligible' or a dotted function path."))
    try:
        policy = import_string(value)
        signature(policy).bind(None, None)
    except (ImportError, ValueError, TypeError, AttributeError):
        _invalid(_("POLICY must reference a function accepting (request, response)."))
    if iscoroutinefunction(policy) or iscoroutinefunction(policy.__call__):
        _invalid(_("POLICY must be synchronous."))
    return policy


def _ip_resolver(value):
    if value is None:
        return None
    try:
        if not isinstance(value, str):
            raise TypeError
        resolver = import_string(value)
        signature(resolver).bind(None)
        if iscoroutinefunction(resolver) or iscoroutinefunction(resolver.__call__):
            raise TypeError
    except (ImportError, ValueError, TypeError, AttributeError):
        _invalid(_("IP_RESOLVER must reference a synchronous function accepting request."))
    return resolver


def get_config():
    options = getattr(settings, "DJANGO_METRIKA", {})
    if not isinstance(options, dict) or options.keys() - OPTIONS:
        _invalid(
            _("expected a dictionary with keys from %(keys)s.")
            % {"keys": ", ".join(sorted(OPTIONS))}
        )
    enabled = options.get("ENABLED", False)
    days = options.get("RETENTION_DAYS", 90)
    count_ips = options.get("COUNT_UNIQUE_IPS", False)
    if type(count_ips) is not bool:
        _invalid(_("COUNT_UNIQUE_IPS must be a boolean."))
    store_ips = options.get("STORE_IP_ADDRESSES", False)
    if type(store_ips) is not bool:
        _invalid(_("STORE_IP_ADDRESSES must be a boolean."))
    if store_ips and not count_ips:
        _invalid(_("STORE_IP_ADDRESSES requires COUNT_UNIQUE_IPS."))
    country_path = options.get("DBIP_COUNTRY_PATH")
    if country_path is not None:
        if not store_ips or not isinstance(country_path, (str, Path)) or not country_path:
            _invalid(_("DBIP_COUNTRY_PATH requires a file path and STORE_IP_ADDRESSES."))
        country_path = Path(country_path)
    security_db = options.get("SECURITY_DB")
    if security_db is not None:
        if (
            not store_ips
            or not isinstance(security_db, (str, Path))
            or not Path(security_db).is_absolute()
            or Path(security_db) == country_path
        ):
            _invalid(
                _("SECURITY_DB requires a separate absolute file path and STORE_IP_ADDRESSES.")
            )
        security_db = Path(security_db)
    if type(enabled) is not bool:
        _invalid(_("ENABLED must be a boolean."))
    if type(days) is not int or not 1 <= days <= 36500:
        _invalid(_("RETENTION_DAYS must be an integer from 1 to 36500."))

    def values(name, default, valid):
        items = options.get(name, default)
        if not isinstance(items, (list, tuple)) or (enabled and not items):
            _invalid(_("%(name)s must be a list, nonempty when enabled.") % {"name": name})
        if not all(valid(item) for item in items):
            _invalid(_("invalid value in %(name)s.") % {"name": name})
        return frozenset(items)

    routes = values(
        "ROUTES",
        [],
        lambda x: isinstance(x, str) and 0 < len(x) <= ROUTE_LENGTH and x.isprintable(),
    )
    pages = options.get("PAGE_ROUTES", [])
    if not isinstance(pages, (list, tuple)) or not all(
        isinstance(route, str) and route in routes for route in pages
    ):
        _invalid(_("PAGE_ROUTES must be a list of names from ROUTES."))
    return Config(
        enabled=enabled,
        routes=routes,
        page_routes=frozenset(pages),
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
        count_unique_ips=count_ips,
        store_ip_addresses=store_ips,
        dbip_country_path=country_path,
        security_db=security_db,
        ip_resolver=_ip_resolver(options.get("IP_RESOLVER")),
    )
