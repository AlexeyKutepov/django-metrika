from django.db import models

from .conf import METHOD_LENGTH, MIME_LENGTH, ROUTE_LENGTH


class DailyCount(models.Model):
    day = models.DateField()
    route = models.CharField(max_length=ROUTE_LENGTH)
    method = models.CharField(max_length=METHOD_LENGTH)
    status = models.PositiveSmallIntegerField()
    content_type = models.CharField(max_length=MIME_LENGTH)
    count = models.PositiveBigIntegerField(default=1)

    class Meta:
        default_permissions = ("view",)
        constraints = (
            models.UniqueConstraint(
                fields=("day", "route", "method", "status", "content_type"),
                name="metrika_daily_key",
            ),
        )
