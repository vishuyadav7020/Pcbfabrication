"""Turn DRF errors into a consistent, friendly JSON shape.

    {"error": "<what went wrong and what to do>", "fields": {...}}
"""

from rest_framework import status
from rest_framework.exceptions import NotAuthenticated, Throttled, ValidationError
from rest_framework.views import exception_handler


def friendly_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, Throttled):
        wait = int(exc.wait or 60)
        response.data = {"error": f"Too many requests. Please try again in about {max(wait // 60, 1)} minute(s)."}
    elif isinstance(exc, NotAuthenticated):
        response.status_code = status.HTTP_401_UNAUTHORIZED
        response.data = {"error": "Please sign in to continue.", "code": "not_authenticated"}
    elif isinstance(exc, ValidationError):
        response.data = {"error": "Please correct the highlighted fields and try again.", "fields": response.data}
    elif response.status_code == status.HTTP_403_FORBIDDEN:
        response.data = {"error": "You don't have permission to do that. Try signing in again."}
    elif response.status_code == status.HTTP_404_NOT_FOUND:
        response.data = {"error": "We couldn't find that. It may have been moved or deleted."}
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        response.data = {"error": str(detail or "Something went wrong. Please try again.")}
    return response
