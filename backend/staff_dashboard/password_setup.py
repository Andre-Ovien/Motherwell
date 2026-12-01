"""Staff email-token redemption with the secret removed before rendering HTML."""

from uuid import UUID

from cryptography.fernet import InvalidToken
from django import forms
from django.contrib import messages
from django.middleware.csrf import rotate_token
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import APIException

from accounts.models import User
from accounts.services import confirm_password_reset
from core.crypto import decrypt_json, encrypt_json

from .auth import _throttle
from .common import STAFF_ROLES, render_page

SESSION_KEY = "staff_password_setup"


class PasswordSetupForm(forms.Form):
    password = forms.CharField(
        min_length=12,
        max_length=128,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Use at least 12 characters; avoid common passwords, personal details, or only numbers.",
    )
    password_confirm = forms.CharField(
        max_length=128,
        label="Confirm password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean(self):
        values = super().clean()
        if values.get("password") != values.get("password_confirm"):
            self.add_error("password_confirm", "The passwords must match.")
        return values


def _invalid(request):
    request.session.pop(SESSION_KEY, None)
    return render_page(
        request,
        "staff_dashboard/error.html",
        {
            "message": "This setup link is invalid or expired. Request a new link from your administrator."
        },
        status=400,
    )


@require_http_methods(["GET", "POST"])
def password_setup(request):
    response = _throttle(request)
    if response:
        if request.GET:
            response["Referrer-Policy"] = "no-referrer"
        return response
    if request.method == "GET" and request.GET:
        try:
            if set(request.GET) != {"user_id", "token"} or any(
                len(request.GET.getlist(key)) != 1 for key in request.GET
            ):
                raise ValueError
            user_id = str(UUID(request.GET["user_id"]))
            token = request.GET["token"]
            if not token or len(token) > 256 or not token.isascii():
                raise ValueError
        except (ValueError, TypeError, KeyError):
            request.session.pop(SESSION_KEY, None)
            response = redirect("staff_dashboard:password_setup")
            response["Referrer-Policy"] = "no-referrer"
            return response
        request.session.flush()
        request.session[SESSION_KEY] = encrypt_json(
            {"user_id": user_id, "token": token, "created": timezone.now().timestamp()}
        )
        request.session.set_expiry(300)
        rotate_token(request)
        response = redirect("staff_dashboard:password_setup")
        response["Referrer-Policy"] = "no-referrer"
        return response
    try:
        pending = decrypt_json(request.session[SESSION_KEY])
        age = timezone.now().timestamp() - pending["created"]
        if not 0 <= age < 300:
            raise ValueError
        user_id = UUID(pending["user_id"])
        if not User.objects.filter(pk=user_id, role__in=STAFF_ROLES, is_active=True).exists():
            raise ValueError
    except (KeyError, TypeError, ValueError, InvalidToken):
        return _invalid(request)
    form = PasswordSetupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            confirm_password_reset(
                user_id=user_id, token=pending["token"], password=form.cleaned_data["password"]
            )
        except APIException:
            form.add_error(
                None,
                "Unable to set this password. Check the password requirements or request a new setup link.",
            )
        else:
            request.session.flush()
            rotate_token(request)
            messages.success(
                request, "Password updated. Sign in with your password and authenticator code."
            )
            return redirect("staff_dashboard:login")
    return render_page(
        request,
        "staff_dashboard/password_setup.html",
        {"form": form},
        status=400 if request.method == "POST" else 200,
    )
