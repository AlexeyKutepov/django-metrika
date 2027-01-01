from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseNotAllowed
from django.template.response import TemplateResponse
from django.urls import path

from .conf import get_config
from .dashboard import ReportFilters, report_data
from .models import DailyCount
from .rules import utc_day
from .security import snapshot


@admin.register(DailyCount)
class DailyCountAdmin(admin.ModelAdmin):
    actions = None

    def has_view_permission(self, request, obj=None):
        # A custom AdminSite can have a broader admission policy than Django's.
        user = request.user
        return user.is_active and user.is_staff and user.has_perm("django_metrika.view_dailycount")

    def has_module_permission(self, request):
        return self.has_view_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        # Expose only the report, never the default row-level admin URLs.
        view = self.admin_site.admin_view(self.changelist_view)
        view.is_metrika_report = True
        return [path("", view, name="django_metrika_dailycount_changelist")]

    def changelist_view(self, request, extra_context=None):
        if not self.has_view_permission(request):
            raise PermissionDenied
        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(["GET", "HEAD"])
        config = get_config()
        show_addresses = config.store_ip_addresses and request.user.is_superuser
        filters = ReportFilters(request.GET, utc_day(), config)
        security = None
        if (
            show_addresses
            and config.enabled
            and config.security_db
            and request.GET.get("metric", "traffic") == "traffic"
        ):
            security = snapshot(config.security_db, request.GET.get("rate_page", 1))
        request.current_app = self.admin_site.name
        context = {
            **self.admin_site.each_context(request),
            "title": self.opts.verbose_name_plural,
            "opts": self.opts,
            "filters": filters,
            "enabled": config.enabled,
            "security": security,
            "rules": {
                name: sorted(getattr(config, name))
                for name in ("routes", "methods", "statuses", "content_types")
            },
            "report": report_data(filters, show_addresses=show_addresses)
            if filters.is_valid()
            else None,
            **(extra_context or {}),
        }
        return TemplateResponse(request, "django_metrika/report.html", context)
