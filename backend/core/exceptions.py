import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, OperationalError
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


def exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(getattr(exc, "message_dict", exc.messages))
    if isinstance(exc, exceptions.ParseError):
        exc = exceptions.ParseError("Invalid JSON request.")
    response = drf_exception_handler(exc, context)
    if response is None:
        if isinstance(exc, IntegrityError):
            response = Response(
                {"code": "conflict", "detail": "The operation conflicts with the current record."},
                status=409,
            )
        elif isinstance(exc, OperationalError):
            response = Response(
                {
                    "code": "temporarily_unavailable",
                    "detail": "Please retry with the same idempotency key.",
                },
                status=503,
            )
        else:
            logging.getLogger(__name__).error(
                "api_failure request_id=%s exception_type=%s",
                getattr(context.get("request"), "request_id", "unknown"),
                type(exc).__name__,
            )
            response = Response(
                {"code": "internal_error", "detail": "An unexpected error occurred."}, status=500
            )
    request = context.get("request")
    if isinstance(response.data, dict):
        response.data["request_id"] = getattr(request, "request_id", None)
    return response
