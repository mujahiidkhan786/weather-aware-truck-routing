"""Base settings shared by every environment. All secrets come from the environment."""
import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR.parent / ".env")  # single project-root .env shared with the frontend


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


SECRET_KEY = env("SECRET_KEY", "")
DEBUG = env_bool("DEBUG", False)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.routing",
    "apps.weather",
    "apps.risk_engine",
    "apps.analysis",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# --- Database: PostgreSQL by default. DATABASE_URL (hosting) wins over DB_* variables.
# DB_ENGINE=sqlite is supported only for quick local experiments and the test-suite.
# Vercel's Neon integration may prefix its variables with the connection name (e.g. STORAGE_DATABASE_URL).
_DB_URL = next((env(n) for n in ("DATABASE_URL", "STORAGE_DATABASE_URL", "POSTGRES_URL", "STORAGE_POSTGRES_URL") if env(n)), "")
if _DB_URL:
    DATABASES = {"default": dj_database_url.parse(_DB_URL, conn_max_age=600, conn_health_checks=True)}
elif env("DB_ENGINE", "postgres") == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME", "weather_truck_routing"),
            "USER": env("DB_USER", "postgres"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "localhost"),
            "PORT": env("DB_PORT", "5432"),
            "CONN_MAX_AGE": 600,
        }
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = []  # no end-user accounts in this app
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# --- CORS
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:5173")
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", FRONTEND_URL)
CORS_ALLOW_METHODS = ["GET", "POST", "OPTIONS"]

# --- REST framework
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exception_handler.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": env("API_THROTTLE_RATE", "120/min"), "analyze": env("ANALYZE_THROTTLE_RATE", "20/min"), "geocode": env("GEOCODE_THROTTLE_RATE", "90/min")},
}

DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024  # request bodies here are tiny JSON
SECURE_REFERRER_POLICY = "same-origin"

SPECTACULAR_SETTINGS = {
    "ENUM_NAME_OVERRIDES": {"RiskLevelEnum": "apps.analysis.models.RISK_CHOICES"},
    "TITLE": "WeatherRoute API",
    "DESCRIPTION": "Weather-aware truck routing: route alternatives, ETA-aware weather "
    "checkpoints, load-adjusted risk and route recommendation.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# --- Cache (weather series are cached per rounded coordinate)
# Process-local by default; set REDIS_URL (and `pip install redis`) for a cache shared across workers.
if env("REDIS_URL"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": env("REDIS_URL")}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "weatherroute"}}

# --- Third-party integrations
GEOAPIFY_API_KEY = env("GEOAPIFY_API_KEY")  # server-side key (routing + geocoding); keep private
GEOAPIFY_BASE_URL = env("GEOAPIFY_BASE_URL", "https://api.geoapify.com")
# Default vehicle mode: truck | heavy_truck | medium_truck | light_truck | truck_dangerous_goods | long_truck | drive
GEOAPIFY_ROUTING_MODE = env("GEOAPIFY_ROUTING_MODE", "truck")
# Geoapify returns ONE route per request, so alternatives are gathered by varying `type` and, if still short of 3
# distinct routes, `avoid`. Duplicates are discarded; fewer routes are reported honestly.
GEOAPIFY_ROUTE_TYPES = env_list("GEOAPIFY_ROUTE_TYPES", "balanced,short,less_maneuvers")
GEOAPIFY_EXTRA_AVOID = env_list("GEOAPIFY_EXTRA_AVOID", "highways,tolls")
GEOCODING_COUNTRY = env("GEOCODING_COUNTRY", "us")
OPEN_METEO_BASE_URL = env("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")

# Dotted module paths implementing the provider contracts in apps/*/providers.py (swap to add providers).
ROUTING_PROVIDER = env("ROUTING_PROVIDER", "apps.routing.services.routing_service")
GEOCODING_PROVIDER = env("GEOCODING_PROVIDER", "apps.routing.services.geocoding_service")
WEATHER_PROVIDER = env("WEATHER_PROVIDER", "apps.weather.services.weather_service")

HTTP_TIMEOUT_SECONDS = float(env("HTTP_TIMEOUT_SECONDS", "15"))
HTTP_MAX_RETRIES = int(env("HTTP_MAX_RETRIES", "3"))

# --- Domain configuration
DEFAULT_CHECKPOINT_INTERVAL = int(env("DEFAULT_CHECKPOINT_INTERVAL", "10"))
ALLOWED_CHECKPOINT_INTERVALS = (10, 25, 50)
ROUTE_ALTERNATIVES = int(env("ROUTE_ALTERNATIVES", "3"))
# Two routes whose geometries overlap more than this fraction are treated as the same route.
ROUTE_DUPLICATE_OVERLAP = float(env("ROUTE_DUPLICATE_OVERLAP", "0.97"))
WEATHER_CACHE_TTL_SECONDS = int(env("WEATHER_CACHE_TTL_SECONDS", "900"))
WEATHER_MAX_WORKERS = int(env("WEATHER_MAX_WORKERS", "4"))  # parallel Open-Meteo batch requests
ROUTING_CACHE_TTL_SECONDS = int(env("ROUTING_CACHE_TTL_SECONDS", "600"))
GEOCODE_CACHE_TTL_SECONDS = int(env("GEOCODE_CACHE_TTL_SECONDS", "86400"))
# An identical analysis (same places, departure, load, interval) created within this window is reused. 0 disables.
ANALYSIS_REUSE_SECONDS = int(env("ANALYSIS_REUSE_SECONDS", "600"))
WEATHER_FORECAST_DAYS = 16  # Open-Meteo maximum
HEATMAP_HOURS = 48
HEATMAP_CORRIDOR_HALF_WIDTH_MILES = float(env("HEATMAP_CORRIDOR_HALF_WIDTH_MILES", "12"))
HEATMAP_MAX_POINTS = int(env("HEATMAP_MAX_POINTS", "150"))
# Optional rest/fuel stops (simplified US property-carrying hours-of-service model; see docs/METHODOLOGY.md §10).
HOS_BREAK_AFTER_HOURS = float(env("HOS_BREAK_AFTER_HOURS", "8"))      # 30-min break required after this much driving
HOS_BREAK_MINUTES = float(env("HOS_BREAK_MINUTES", "30"))
HOS_DRIVING_LIMIT_HOURS = float(env("HOS_DRIVING_LIMIT_HOURS", "11"))  # max driving before a long rest
HOS_WINDOW_HOURS = float(env("HOS_WINDOW_HOURS", "14"))                # max elapsed on-duty window before a long rest
HOS_OFF_DUTY_HOURS = float(env("HOS_OFF_DUTY_HOURS", "10"))
FUEL_STOP_INTERVAL_MILES = float(env("FUEL_STOP_INTERVAL_MILES", "500"))  # 0 disables fuel stops
FUEL_STOP_MINUTES = float(env("FUEL_STOP_MINUTES", "20"))
# How "No Travel" miles influence ranking: strict_spec | no_travel_first | no_travel_as_severe
NO_TRAVEL_RANKING_POLICY = env("NO_TRAVEL_RANKING_POLICY", "strict_spec")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"std": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "std"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}
