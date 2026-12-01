import io
import uuid

from django.conf import settings
from django.http import JsonResponse
from django.utils.cache import patch_vary_headers

ACCOUNT_DELETION_PATH = "/account-deletion/request/"


class RequestSafetyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = uuid.uuid4().hex
        if (
            request.path.startswith(("/api/", "/staff/"))
            or request.path_info == ACCOUNT_DELETION_PATH
        ) and request.method in {
            "POST",
            "PUT",
            "PATCH",
        }:
            limit = settings.DATA_UPLOAD_MAX_MEMORY_SIZE
            try:
                declared = int(request.META.get("CONTENT_LENGTH") or 0)
            except ValueError:
                return self.finish(
                    request, JsonResponse({"code": "invalid_content_length"}, status=400)
                )
            if declared < 0 or declared > limit:
                return self.finish(request, JsonResponse({"code": "request_too_large"}, status=413))
            # Bound the actual read as well as the declared size, including ASGI
            # requests lacking Content-Length. Rewind for the JSON parser.
            raw = request.read(limit + 1)
            if len(raw) > limit:
                return self.finish(request, JsonResponse({"code": "request_too_large"}, status=413))
            request._body = raw
            request._stream = io.BytesIO(raw)
        return self.finish(request, self.get_response(request))

    @staticmethod
    def finish(request, response):
        response["X-Request-ID"] = request.request_id
        is_api = request.path.startswith("/api/")
        is_account_deletion = request.path_info == ACCOUNT_DELETION_PATH
        if is_api or is_account_deletion:
            response["Cache-Control"] = "no-store, private"
            response["Pragma"] = "no-cache"
        if is_api:
            response["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
            patch_vary_headers(response, ["Authorization"])
        if is_account_deletion:
            response["Referrer-Policy"] = "same-origin"
            response["X-Frame-Options"] = "DENY"
            style_nonce = getattr(request, "deletion_style_nonce", None)
            policy = (
                "default-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
            )
            if style_nonce:
                policy += f"; style-src 'nonce-{style_nonce}'"
            response["Content-Security-Policy"] = policy
        return response
