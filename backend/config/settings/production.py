"""Production settings: fail fast on missing secrets, enforce HTTPS."""
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import SECRET_KEY, env, env_bool, env_list

DEBUG = False

# Vercel: accept the deployment's own hostnames automatically, and serve the few static files (admin, API docs)
# straight from the installed apps, since serverless deploys have no collectstatic step.
if env("VERCEL"):  # noqa: F405
    for _var in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        if env(_var) and env(_var) not in ALLOWED_HOSTS:  # noqa: F405
            ALLOWED_HOSTS.append(env(_var))  # noqa: F405
    WHITENOISE_USE_FINDERS = True
    if env("RUN_MIGRATIONS_ON_START", "1") == "1":
        MIDDLEWARE = ["core.migrate_on_start.MigrateOnStartMiddleware", *MIDDLEWARE]  # noqa: F405
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY must be set in production.")
if not ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured("ALLOWED_HOSTS must be set in production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "")
