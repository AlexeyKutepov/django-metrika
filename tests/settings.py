import os

SECRET_KEY = "testing-only"
ROOT_URLCONF = "tests.urls"
INSTALLED_APPS = ["django_metrika"]
MIDDLEWARE = ["django_metrika.middleware.CountResponsesMiddleware"]
USE_TZ = True
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
if os.getenv("PGDATABASE"):
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["PGDATABASE"],
    }
