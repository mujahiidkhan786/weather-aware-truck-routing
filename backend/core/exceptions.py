"""Domain exceptions. Each carries a user-safe message and an HTTP status."""


class ApiError(Exception):
    status_code = 500
    code = "internal_error"
    default_message = "Something went wrong."

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)


class ConfigurationError(ApiError):
    status_code = 503
    code = "not_configured"
    default_message = "The service is not configured."


class UpstreamError(ApiError):
    status_code = 502
    code = "upstream_error"
    default_message = "An upstream data provider failed. Please try again."


class UpstreamRateLimited(UpstreamError):
    status_code = 503
    code = "upstream_rate_limited"
    default_message = "An upstream data provider is rate-limiting requests. Please retry shortly."


class GeocodingError(ApiError):
    status_code = 422
    code = "geocoding_failed"
    default_message = "The location could not be found."


class RoutingError(ApiError):
    status_code = 422
    code = "routing_failed"
    default_message = "No drivable route could be found between these locations."
