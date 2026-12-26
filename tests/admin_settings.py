from . import settings as base

DATABASES = base.DATABASES
SECRET_KEY = base.SECRET_KEY
USE_TZ = base.USE_TZ

ROOT_URLCONF = "tests.admin_urls"
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_metrika",
]
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django_metrika.middleware.CountResponsesMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]
STATIC_URL = "/static/"
DJANGO_METRIKA = {
    "ENABLED": True,
    "ROUTES": ["catalog:list", "catalog:detail", "admin:django_metrika_dailycount_changelist"],
    "POLICY": "all_eligible",
}
