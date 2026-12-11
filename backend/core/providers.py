"""Provider loading: external-data modules are resolved from settings so they can be swapped."""
from importlib import import_module

from django.conf import settings


def load_provider(setting_name: str):
    """Import the module named by `settings.<setting_name>` (e.g. WEATHER_PROVIDER)."""
    return import_module(getattr(settings, setting_name))
