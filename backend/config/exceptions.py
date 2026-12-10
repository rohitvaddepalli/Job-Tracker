from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class RateLimitExceededError(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "Rate limit exceeded."
    default_code = "rate_limit_exceeded"

    def __init__(self, message: str, retry_after_seconds: int = 60):
        self.retry_after_seconds = retry_after_seconds
        super().__init__(detail=message, code=self.default_code)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    code = getattr(exc, "default_code", "api_error")
    if hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        if isinstance(codes, str):
            code = codes

    message = "An error occurred."
    if isinstance(response.data, dict) and "detail" in response.data:
        message = str(response.data["detail"])
    elif isinstance(response.data, dict):
        message = "; ".join(f"{k}: {v}" for k, v in response.data.items())
    elif isinstance(response.data, list) and response.data:
        message = str(response.data[0])

    error_payload = {
        "code": code,
        "message": message,
    }
    if isinstance(exc, RateLimitExceededError):
        error_payload["retry_after_seconds"] = exc.retry_after_seconds

    response.data = {"error": error_payload}
    return response
