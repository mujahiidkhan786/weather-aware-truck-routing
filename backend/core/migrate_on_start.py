"""Apply pending migrations once per serverless instance, on its first request (Vercel has no release step).

Guarded by a Postgres advisory lock so parallel cold starts never race. Enabled only on Vercel (see
production settings); set RUN_MIGRATIONS_ON_START=0 to disable.
"""
import logging
import threading

from django.core.management import call_command
from django.db import connection

logger = logging.getLogger(__name__)
_LOCK_ID = 727001
_done = False
_mutex = threading.Lock()


def migrate_once() -> None:
    global _done
    if _done:
        return
    with _mutex:
        if _done:
            return
        postgres = connection.vendor == "postgresql"
        try:
            if postgres:
                with connection.cursor() as cur:
                    cur.execute("SELECT pg_advisory_lock(%s)", [_LOCK_ID])
            try:
                call_command("migrate", interactive=False, verbosity=1)
                logger.info("Startup migrations applied")
            finally:
                if postgres:
                    with connection.cursor() as cur:
                        cur.execute("SELECT pg_advisory_unlock(%s)", [_LOCK_ID])
        except Exception:  # keep serving; the error is visible in the Vercel function logs
            logger.exception("Startup migration failed")
        _done = True


class MigrateOnStartMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        migrate_once()
        return self.get_response(request)
