"""Uniform JSON error envelope: {"error": {"code", "message", "details?"}}."""
import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler

from .exceptions import ApiError

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    if isinstance(exc, ApiError):
        if exc.status_code >= 500:
            logger.warning("API error %s: %s", exc.code, exc.message)
        return Response({"error": {"code": exc.code, "message": exc.message}}, status=exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled exception", exc_info=exc)
        return Response(
            {"error": {"code": "internal_error", "message": "An unexpected error occurred."}}, status=500
        )

    if response.status_code == 400:
        message, details = "The request was invalid.", response.data
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        message, details = str(detail or "Request failed."), None
    body = {"code": "validation_error" if response.status_code == 400 else "request_failed", "message": message}
    if details is not None:
        body["details"] = details
    response.data = {"error": body}
    return response
