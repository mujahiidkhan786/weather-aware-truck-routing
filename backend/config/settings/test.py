from .base import *  # noqa: F401,F403
from .base import env

SECRET_KEY = "test-secret-key"
DEBUG = False
# SQLite in memory by default; `TEST_DB=postgres` runs the suite on the PostgreSQL from .env
# (Django creates and drops a separate test_<DB_NAME> database).
if env("TEST_DB") != "postgres":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}
GEOAPIFY_API_KEY = "test-key"
HTTP_MAX_RETRIES = 2
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": []}  # noqa: F405
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
