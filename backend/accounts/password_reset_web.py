"""Member recovery in a short-lived browser context, separate from staff login."""

import re
import secrets
from functools import wraps
from importlib import import_module
from types import SimpleNamespace
from uuid import UUID

from cryptography.fernet import InvalidToken
from django import forms
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.middleware.csrf import rotate_token
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import APIException

from accounts.models import User
from accounts.services import confirm_password_reset
from core.crypto import decrypt_json, encrypt_json
from core.throttling import AuthThrottle

SESSION_KEY = "member_password_reset"
COOKIE_NAME = "motherwell_member_recovery"
CONTEXT_TTL_SECONDS = 300
_TOKEN = re.compile(r"[0-9a-z]{1,16}-[0-9a-f]{32}", re.ASCII)
_COOKIE = re.compile(r"[0-9a-z]{32}", re.ASCII)


class MemberPasswordResetForm(forms.Form):
    password = forms.CharField(
        label="New password",
        min_length=12,
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Use at least 12 characters. Avoid common passwords or personal details.",
    )
    password_confirm = forms.CharField(
        label="Confirm new password",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean(self):
        values = super().clean()
        if values.get("password") != values.get("password_confirm"):
            self.add_error("password_confirm", "The passwords must match.")
        return values


def _page(request, *, form=None, message=None, success=False, status=200):
    return render(
        request,
        "accounts/password_reset.html",
        {
            "form": form,
            "message": message,
            "success": success,
            "style_nonce": request.recovery_style_nonce,
        },
        status=status,
    )


def _invalid(request):
    request.member_recovery_session.flush()
    return _page(
        request,
        message="This reset link is invalid or expired. Request a new link from the MotherWell app.",
        status=400,
    )


def _secure_browser_response(view):
    @wraps(view)
    def secured(request, *args, **kwargs):
        # The existing staff cookie is intentionally limited to /staff/. Never
        # broaden it or reuse an authenticated browser session for recovery.
        session_key = request.COOKIES.get(COOKIE_NAME, "")
        if not _COOKIE.fullmatch(session_key):
            session_key = None
        session_store = import_module(settings.SESSION_ENGINE).SessionStore
        request.member_recovery_session = session_store(session_key=session_key)
        request.recovery_style_nonce = secrets.token_urlsafe(18)
        response = view(request, *args, **kwargs)
        recovery = request.member_recovery_session
        cookie_path = reverse("member_password_reset")
        if recovery.modified:
            if recovery.is_empty():
                response.delete_cookie(COOKIE_NAME, path=cookie_path, samesite="Lax")
            else:
                recovery.save()
                response.set_cookie(
                    COOKIE_NAME,
                    recovery.session_key,
                    max_age=CONTEXT_TTL_SECONDS,
                    path=cookie_path,
                    secure=settings.SESSION_COOKIE_SECURE or request.is_secure(),
                    httponly=True,
                    samesite="Lax",
                )
        response["Cache-Control"] = "no-store, private"
        response["Pragma"] = "no-cache"
        response["Referrer-Policy"] = "no-referrer"
        response["X-Frame-Options"] = "DENY"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = (
            "default-src 'none'; base-uri 'none'; form-action 'self'; "
            "frame-ancestors 'none'; "
            f"style-src 'nonce-{request.recovery_style_nonce}'"
        )
        return response

    return secured


def _throttled(request):
    # AuthThrottle needs only these attributes. Do not repurpose request.user or
    # copy passwords, reset tokens, or arbitrary form bodies into rate-limit keys.
    throttle_request = SimpleNamespace(META=request.META, data={})
    try:
        allowed = AuthThrottle().allow_request(throttle_request, None)
    except APIException:
        return _page(
            request,
            message="Password recovery is temporarily unavailable. Please try again shortly.",
            status=503,
        )
    if not allowed:
        response = _page(
            request,
            message="Too many attempts. Please wait a minute before trying again.",
            status=429,
        )
        response["Retry-After"] = "60"
        return response
    return None


def _link_context(query):
    if set(query) != {"user_id", "token"} or any(len(query.getlist(key)) != 1 for key in query):
        raise ValueError
    user_id = query["user_id"]
    token = query["token"]
    if len(user_id) > 36 or not _TOKEN.fullmatch(token):
        raise ValueError
    return {
        "user_id": str(UUID(user_id)),
        "token": token,
        "created": timezone.now().timestamp(),
    }


def _pending_context(request):
    pending = decrypt_json(request.member_recovery_session[SESSION_KEY])
    if set(pending) != {"user_id", "token", "created"}:
        raise ValueError
    if not 0 <= timezone.now().timestamp() - pending["created"] < CONTEXT_TTL_SECONDS:
        raise ValueError
    if not isinstance(pending["token"], str) or not _TOKEN.fullmatch(pending["token"]):
        raise ValueError
    pending["user_id"] = UUID(pending["user_id"])
    return pending


def _member_query(user_id):
    return User.objects.filter(
        pk=user_id,
        role=User.Role.MEMBER,
        is_active=True,
        is_staff=False,
        is_superuser=False,
        email_verified_at__isnull=False,
    )


@_secure_browser_response
@require_http_methods(["GET", "POST"])
@csrf_protect
@sensitive_post_parameters("password", "password_confirm")
def reset_password(request):
    throttled = _throttled(request)
    if request.method == "GET" and request.GET:
        recovery = request.member_recovery_session
        recovery.flush()
        if throttled is None:
            try:
                recovery[SESSION_KEY] = encrypt_json(_link_context(request.GET))
                recovery.set_expiry(CONTEXT_TTL_SECONDS)
                rotate_token(request)
            except (ValueError, TypeError, KeyError):
                pass
        # Even malformed/throttled links lose their query before any HTML is
        # returned. The clean request supplies the generic error/throttle page.
        return redirect("member_password_reset")
    if throttled is not None:
        return throttled
    if request.GET:
        return _invalid(request)
    try:
        pending = _pending_context(request)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, InvalidToken):
        return _invalid(request)
    member = _member_query(pending["user_id"]).first()
    if member is None or not default_token_generator.check_token(member, pending["token"]):
        return _invalid(request)
    form = MemberPasswordResetForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if set(request.POST) - {"password", "password_confirm", "csrfmiddlewaretoken"} or any(
            len(request.POST.getlist(key)) != 1 for key in request.POST
        ):
            return _page(
                request,
                message="Please reopen your reset link and try again.",
                status=400,
            )
        if form.is_valid():
            try:
                # Hold the same user lock as the domain service. A concurrent
                # role, verification, or activity change cannot turn this public
                # member form into a staff credential-recovery path.
                with transaction.atomic():
                    if _member_query(pending["user_id"]).select_for_update().first() is None:
                        return _invalid(request)
                    confirm_password_reset(
                        user_id=pending["user_id"],
                        token=pending["token"],
                        password=form.cleaned_data["password"],
                    )
            except APIException:
                form.add_error(
                    None,
                    "Unable to update this password. Check the password requirements or request a new reset link.",
                )
            else:
                request.member_recovery_session.flush()
                rotate_token(request)
                return _page(request, success=True)
    return _page(request, form=form, status=400 if request.method == "POST" else 200)
