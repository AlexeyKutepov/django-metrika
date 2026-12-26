from django.apps import AppConfig
from django.core import checks
from django.core.exceptions import ImproperlyConfigured

from .conf import get_config


class MetrikaConfig(AppConfig):
    name = "django_metrika"
    verbose_name = "Django Metrika"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        checks.register(check_settings)


def check_settings(app_configs, **kwargs):
    try:
        get_config()
    except ImproperlyConfigured as exc:
        return [checks.Error(str(exc), id="django_metrika.E001")]
    return []
