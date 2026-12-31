import logging
from urllib.parse import quote

from asgiref.sync import iscoroutinefunction, sync_to_async
from django.core.exceptions import MiddlewareNotUsed
from django.utils.decorators import sync_and_async_middleware
from django.utils.translation import gettext as _

from .audience import classify
from .conf import get_config
from .rules import client_address, ip_digest, response_key
from .security import RequestMonitor
from .storage import increment, increment_ip, increment_page

logger = logging.getLogger(__name__)


@sync_and_async_middleware
def RequestRateMiddleware(get_response):
    """Security monitor for policy-approved responses, including unresolved URLs and errors."""
    config = get_config()
    if not config.enabled or not config.security_db:
        raise MiddlewareNotUsed
    monitor = RequestMonitor(config.security_db)

    def record(request, response):
        if response.status_code == 200 and getattr(
            getattr(request.resolver_match, "func", None), "is_metrika_report", False
        ):
            return
        try:
            if config.policy is not None and config.policy(request, response) is not True:
                return
            address = client_address(request, config.ip_resolver)
            if address is not None:
                monitor.record(address, response.status_code)
        except Exception as exc:  # noqa: BLE001 - custom resolvers may raise any exception
            monitor.failed(exc)

    return _after_response(get_response, record)


@sync_and_async_middleware
def TrafficMiddleware(get_response):
    config = get_config()
    if not config.enabled:
        raise MiddlewareNotUsed

    def record(request, response):
        try:
            key = response_key(config, request, response)
            if not key:
                return
            increment(key)
        except Exception as exc:  # noqa: BLE001 - a custom policy may raise any exception
            # Policy and database exceptions can contain private request data.
            logger.warning(_("Skipped traffic counter (%s)"), type(exc).__name__)
            return
        digest = b""
        if config.count_unique_ips:
            try:
                address = client_address(request, config.ip_resolver)
                if address is not None:
                    stored = str(address) if config.store_ip_addresses else None
                    digest = ip_digest(address)
                    increment_ip(
                        key,
                        digest,
                        address=stored,
                        audience=classify(request, key.content_type),
                    )
            except Exception as exc:  # noqa: BLE001 - custom resolvers may raise any exception
                logger.warning(_("Skipped IP counter (%s)"), type(exc).__name__)

        if key.route in config.page_routes:
            try:
                path = request.path
                if (
                    path.startswith("/")
                    and not path.startswith("//")
                    and "\\" not in path
                    and path.isprintable()
                    and len(path) <= 512
                    and not {".", ".."}.intersection(path.split("/"))
                ):
                    encoded = quote(path, safe="/")
                    if len(encoded) <= 512:
                        increment_page(key, encoded, digest)
            except Exception as exc:  # noqa: BLE001 - analytics must not break responses
                logger.warning(_("Skipped page counter (%s)"), type(exc).__name__)

    return _after_response(get_response, record)


def _after_response(get_response, record):
    if iscoroutinefunction(get_response):
        record_async = sync_to_async(record, thread_sensitive=True)

        async def middleware(request):
            response = await get_response(request)
            await record_async(request, response)
            return response

    else:

        def middleware(request):
            response = get_response(request)
            record(request, response)
            return response

    return middleware


# Keep existing settings from the first two alpha versions working.
CountResponsesMiddleware = TrafficMiddleware
