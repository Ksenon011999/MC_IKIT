import logging

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)

PROBLEM_BASE_URI = "https://mc-ikit.example/problems/"

PROBLEM_META = {
    400: ("bad-request", "Bad Request"),
    401: ("unauthorized", "Unauthorized"),
    403: ("forbidden", "Forbidden"),
    404: ("not-found", "Not Found"),
    405: ("method-not-allowed", "Method Not Allowed"),
    409: ("conflict", "Conflict"),
    415: ("unsupported-media-type", "Unsupported Media Type"),
    422: ("validation-error", "Validation Error"),
    500: ("internal-error", "Internal Server Error"),
}


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state of the resource."
    default_code = "conflict"


def _problem_type(status_code):
    slug, title = PROBLEM_META.get(status_code, ("about:blank", "Error"))
    return f"{PROBLEM_BASE_URI}{slug}", title


def _detail_text(data, status_code):
    if isinstance(data, dict):
        detail = data.get("detail")
        if detail:
            return str(detail)
    if isinstance(data, (list, tuple)) and data:
        return str(data[0])
    if status_code == 422:
        return "Request validation failed."
    return PROBLEM_META.get(status_code, ("", "Error"))[1]


def problem_exception_handler(exc, context):
    """Render every API error as RFC 9457 ``application/problem+json``."""

    response = exception_handler(exc, context)

    if response is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        problem_type, title = _problem_type(500)
        return Response(
            {
                "type": problem_type,
                "title": title,
                "status": 500,
                "detail": "An unexpected error occurred.",
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content_type="application/problem+json",
        )

    status_code = response.status_code
    if isinstance(exc, ValidationError) and status_code == status.HTTP_400_BAD_REQUEST:
        status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    problem_type, title = _problem_type(status_code)
    problem = {
        "type": problem_type,
        "title": title,
        "status": status_code,
        "detail": _detail_text(response.data, status_code),
    }

    include_errors = isinstance(exc, ValidationError) or (
        isinstance(response.data, dict) and "detail" not in response.data
    )
    if include_errors:
        problem["errors"] = response.data

    return Response(
        problem,
        status=status_code,
        content_type="application/problem+json",
        headers=response.headers,
    )
