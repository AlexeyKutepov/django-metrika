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


class DailyIPCount(models.Model):
    """One counter per address and bucket. Literal addresses are opt-in."""

    bucket = models.ForeignKey(DailyCount, on_delete=models.CASCADE, related_name="ip_counts")
    digest = models.BinaryField(max_length=32)
    audience = models.PositiveSmallIntegerField(editable=False, null=True)
    address = models.GenericIPAddressField(null=True, blank=True, editable=False)
    count = models.PositiveBigIntegerField(default=1)

    class Meta:
        default_permissions = ()
        constraints = (
            models.UniqueConstraint(fields=("bucket", "digest"), name="metrika_bucket_ip"),
        )


class DailyPageCount(models.Model):
    """The empty digest groups views with no attributable IP."""

    bucket = models.ForeignKey(DailyCount, on_delete=models.CASCADE, related_name="page_counts")
    path = models.CharField(max_length=512)
    digest = models.BinaryField(max_length=32)
    count = models.PositiveBigIntegerField(default=1)

    class Meta:
        default_permissions = ()
        constraints = (
            models.UniqueConstraint(fields=("bucket", "path", "digest"), name="metrika_page_ip"),
        )
