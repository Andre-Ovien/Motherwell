"""Password-confirmed browser intake for the member closure review queue."""

import secrets
from types import SimpleNamespace
from uuid import uuid4

from django import forms
from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from accounts import privacy
from accounts.models import User
from core.throttling import AuthThrottle

INVALID_CREDENTIALS = (
    "We couldn’t verify your account. Check your email and password and try again."
)


class DeletionRequestForm(forms.Form):
    email = forms.EmailField(
        max_length=254, widget=forms.EmailInput(attrs={"autocomplete": "username"})
    )
    current_password = forms.CharField(
        label="Current password",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    acknowledge_retention = forms.BooleanField(
        label="I’m requesting account deletion and understand that records may need to be retained."
    )
    submission_id = forms.UUIDField(widget=forms.HiddenInput)


def _page(request, *, form=None, message=None, received=False, status=200):
    request.deletion_style_nonce = secrets.token_urlsafe(18)
    return render(
        request,
        "accounts/account_deletion.html",
        {
            "form": form,
            "message": message,
            "received": received,
            "style_nonce": request.deletion_style_nonce,
        },
        status=status,
    )


@require_http_methods(["GET", "POST"])
@csrf_protect
@sensitive_post_parameters("current_password")
def request_account_deletion(request):
    if request.GET:
        return _page(request, message="Open the request page again to continue.", status=400)
    if not settings.WEB_ACCOUNT_DELETION_ENABLED:
        return _page(
            request,
            message="Online deletion requests are currently unavailable.",
            status=404,
        )
    if request.method == "GET":
        return _page(request, form=DeletionRequestForm(initial={"submission_id": uuid4()}))
    if request.content_type != "application/x-www-form-urlencoded":
        return _page(request, message="Reload the page and try again.", status=415)

    form = DeletionRequestForm(request.POST)
    if set(request.POST) - {*form.fields, "csrfmiddlewaretoken"} or any(
        len(request.POST.getlist(field)) != 1 for field in request.POST
    ):
        return _page(request, message="Reload the page and try again.", status=400)

    throttle = AuthThrottle()
    throttle_request = SimpleNamespace(
        META=request.META, data={"email": request.POST.get("email", "")[:254]}
    )
    try:
        allowed = throttle.allow_request(throttle_request, None)
    except APIException:
        return _page(request, message="Please try again shortly.", status=503)
    if not allowed:
        response = _page(
            request, message="Too many attempts. Wait a minute and try again.", status=429
        )
        response["Retry-After"] = str(throttle.wait())
        return response
    if not form.is_valid():
        return _page(request, form=form, status=400)

    values = form.cleaned_data
    actor = User.objects.filter(
        email=User.objects.normalize_email(values["email"]),
        role=User.Role.MEMBER,
        is_active=True,
        is_staff=False,
        is_superuser=False,
        email_verified_at__isnull=False,
    ).first()
    if actor is None or not actor.has_usable_password():
        # Match the normal password-hashing cost for ineligible accounts.
        User().set_password(values["current_password"])
        form.add_error(None, INVALID_CREDENTIALS)
        return _page(request, form=form, status=400)
    try:
        privacy.create_request(
            actor=actor,
            submission_id=values["submission_id"],
            current_password=values["current_password"],
            acknowledge_retention=values["acknowledge_retention"],
            reuse_open=True,
        )
    except (PermissionDenied, ValidationError, Http404):
        form.add_error(None, INVALID_CREDENTIALS)
        return _page(request, form=form, status=400)
    except privacy.ClosureConflict:
        return _page(request, message="Reload the page and try again.", status=409)
    return _page(request, received=True)
