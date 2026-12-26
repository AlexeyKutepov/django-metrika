from django.db import models
from django.utils.translation import gettext_lazy as _

from .conf import METHOD_LENGTH, MIME_LENGTH, ROUTE_LENGTH


class DailyCount(models.Model):
    day = models.DateField()
    route = models.CharField(max_length=ROUTE_LENGTH)
    method = models.CharField(max_length=METHOD_LENGTH)
    status = models.PositiveSmallIntegerField()
    content_type = models.CharField(max_length=MIME_LENGTH)
    count = models.PositiveBigIntegerField(default=1)

    class Meta:
        verbose_name = _("Traffic")
        verbose_name_plural = _("Traffic")
        default_permissions = ("view",)
        constraints = (
            models.UniqueConstraint(
                fields=("day", "route", "method", "status", "content_type"),
                name="metrika_daily_key",
            ),
        )
