from django.contrib import admin
from django.urls import include, path

from django_metrika.admin import DailyCountAdmin
from django_metrika.models import DailyCount

custom_site = admin.AdminSite(name="custom")
custom_site.register(DailyCount, DailyCountAdmin)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("custom/", custom_site.urls),
    path("", include("tests.urls")),
]
