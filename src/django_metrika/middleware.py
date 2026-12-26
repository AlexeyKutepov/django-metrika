import logging

from asgiref.sync import iscoroutinefunction, sync_to_async
from django.core.exceptions import MiddlewareNotUsed
from django.utils.decorators import sync_and_async_middleware
from django.utils.translation import gettext as _

from .conf import get_config
from .rules import response_key
from .storage import increment

logger = logging.getLogger(__name__)


@sync_and_async_middleware
def TrafficMiddleware(get_response):
    config = get_config()
    if not config.enabled:
        raise MiddlewareNotUsed

    def record(request, response):
        try:
            key = response_key(config, request, response)
            if key:
                increment(key)
        except Exception as exc:  # noqa: BLE001 - a custom policy may raise any exception
            # Policy and database exceptions can contain private request data.
            logger.warning(_("Skipped traffic counter (%s)"), type(exc).__name__)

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
