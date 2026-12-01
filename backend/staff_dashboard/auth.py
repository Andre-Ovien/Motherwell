from cryptography.fernet import InvalidToken
from django import forms
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST
from rest_framework.exceptions import APIException

from accounts import services
from accounts.staff_assurance import local_browser_request
from core.crypto import decrypt_json, encrypt_json
from core.throttling import AuthThrottle

from . import local_host_login
from .common import STAFF_AUTH_SESSION_KEY, STAFF_LAST_SEEN_KEY, render_page, staff_required


class LoginForm(forms.Form):
    email = forms.EmailField(
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        max_length=128, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )


class MFAForm(forms.Form):
    code = forms.RegexField(
        r"^[0-9]{6}$",
        label="Authentication code",
        max_length=6,
        widget=forms.TextInput(
            attrs={"autocomplete": "one-time-code", "inputmode": "numeric", "autofocus": True}
        ),
    )


def _throttle(request, email=""):
    request.data = {"email": email}
    if not AuthThrottle().allow_request(request, None):
        return render_page(
            request,
            "staff_dashboard/error.html",
            {"message": "Too many sign-in attempts. Try again shortly."},
            status=429,
        )
    return None


def _open_workspace(request, issued):
    # Only the browser session binding is retained.
    django_login(request, issued.session.user, backend="django.contrib.auth.backends.ModelBackend")
    request.session.pop("staff_pending_mfa", None)
    request.session[STAFF_AUTH_SESSION_KEY] = str(issued.session.pk)
    request.session[STAFF_LAST_SEEN_KEY] = timezone.now().timestamp()
    request.session.set_expiry(1200)
    return redirect("staff_dashboard:home")


@require_http_methods(["GET", "POST"])
def login(request):
    if request.staff_auth:
        return redirect("staff_dashboard:home")
    form = LoginForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        try:
            response = _throttle(request, request.POST.get("email", ""))
            if response:
                return response
            if form.is_valid():
                challenge = services.begin_login(
                    form.cleaned_data["email"],
                    form.cleaned_data["password"],
                    staff_only=True,
                    local_browser=local_browser_request(request),
                )
                request.session.flush()
                if isinstance(challenge, services.IssuedSession):
                    return _open_workspace(request, challenge)
                remembered = local_host_login.resume(request, challenge["challenge"])
                if remembered is not None:
                    return _open_workspace(request, remembered)
                request.session["staff_pending_mfa"] = encrypt_json(
                    {"challenge": challenge["challenge"]}
                )
                request.session.set_expiry(min(challenge["expires_in"], 300))
                return redirect("staff_dashboard:mfa")
        except APIException as error:
            if error.status_code >= 500:
                return render_page(
                    request,
                    "staff_dashboard/error.html",
                    {"message": "Sign-in is temporarily unavailable."},
                    status=error.status_code,
                )
            form.add_error(None, "Sign-in failed. Check your details and try again.")
    return render_page(
        request,
        "staff_dashboard/login.html",
        {"form": form},
        status=400 if request.method == "POST" else 200,
    )


@require_http_methods(["GET", "POST"])
def mfa(request):
    if request.staff_auth:
        return redirect("staff_dashboard:home")
    encrypted = request.session.get("staff_pending_mfa")
    if not encrypted:
        return redirect("staff_dashboard:login")
    form = MFAForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        try:
            response = _throttle(request)
            if response:
                return response
            if form.is_valid():
                challenge = decrypt_json(encrypted)["challenge"]
                issued = services.verify_mfa(
                    challenge, form.cleaned_data["code"], channel="browser"
                )
                if issued is not None:
                    response = _open_workspace(request, issued)
                    local_host_login.remember(request, response, issued.session)
                    return response
                form.add_error(
                    None, "The code is invalid or expired. Try again or restart sign-in."
                )
        except (InvalidToken, KeyError, TypeError, ValueError):
            request.session.flush()
            return redirect("staff_dashboard:login")
        except APIException as error:
            return render_page(
                request,
                "staff_dashboard/error.html",
                {"message": "Sign-in is temporarily unavailable."},
                status=error.status_code,
            )
    return render_page(
        request,
        "staff_dashboard/mfa.html",
        {"form": form},
        status=400 if request.method == "POST" else 200,
    )


@require_POST
@staff_required
def logout(request):
    services.revoke_session(request.staff_auth, user=request.user)
    django_logout(request)
    response = redirect("staff_dashboard:login")
    response["Clear-Site-Data"] = '"cache"'
    return response
