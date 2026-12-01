import re
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import AccountClosureEvent, AccountClosureRequest, AuthSession, User
from core.throttling import AuthThrottle, ThrottleUnavailable

pytestmark = pytest.mark.django_db
PASSWORD = "synthetic closure test password"


@pytest.fixture
def request_page(settings):
    settings.WEB_ACCOUNT_DELETION_ENABLED = True
    client = Client(enforce_csrf_checks=True)
    path = reverse("member_account_deletion")
    response = client.get(path, secure=True)
    assert response.status_code == 200
    return client, path, response


def member(email="member@example.test", password=PASSWORD, **kwargs):
    return User.objects.create_user(
        email, password, **{"email_verified_at": timezone.now(), **kwargs}
    )


def submit(request_page, *, referer=None, **values):
    client, path, _ = request_page
    data = {
        "email": "member@example.test",
        "current_password": PASSWORD,
        "acknowledge_retention": "on",
        "submission_id": str(uuid4()),
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        **values,
    }
    return client.post(
        path,
        urlencode(data),
        content_type="application/x-www-form-urlencoded",
        secure=True,
        HTTP_REFERER=referer or f"https://testserver{path}",
    )


def test_creates_a_single_review_request_with_retries_and_no_login(request_page):
    owner = member()
    _, _, page = request_page
    assert page.headers["Cache-Control"] == "no-store, private"
    assert page.headers["Referrer-Policy"] == "same-origin"
    nonce = re.search(r'<style nonce="([^"]+)">', page.content.decode()).group(1)
    assert f"'nonce-{nonce}'" in page.headers["Content-Security-Policy"]
    first_id = uuid4()
    for submission_id in (first_id, first_id, uuid4()):
        response = submit(request_page, submission_id=submission_id)
        assert response.status_code == 200
        assert b"Request received" in response.content
        assert PASSWORD.encode() not in response.content
        assert "motherwell_staff_session" not in response.cookies
    row = AccountClosureRequest.objects.get(member=owner)
    assert row.submission_id == first_id
    assert row.status == AccountClosureRequest.Status.SUBMITTED
    assert AccountClosureEvent.objects.filter(request=row).count() == 1
    owner.refresh_from_db()
    assert owner.is_active
    assert not AuthSession.objects.exists()


def test_requires_password_and_active_verified_member_account(request_page):
    member()
    member("unverified@example.test", email_verified_at=None)
    member("inactive@example.test", is_active=False)
    member("staff@example.test", role=User.Role.CARE, is_staff=True)
    member("external@example.test", password=None)
    for email, password in (
        ("member@example.test", "Wrong"),
        ("missing@example.test", PASSWORD),
        ("unverified@example.test", PASSWORD),
        ("inactive@example.test", PASSWORD),
        ("staff@example.test", PASSWORD),
        ("external@example.test", PASSWORD),
    ):
        response = submit(request_page, email=email, current_password=password)
        assert response.status_code == 400
        assert "We couldn’t verify your account.".encode() in response.content
        assert password.encode() not in response.content
    assert not AccountClosureRequest.objects.exists()
    assert not AuthSession.objects.exists()


def test_requires_csrf_and_explicit_confirmation(request_page):
    member()
    assert submit(request_page, csrfmiddlewaretoken="").status_code == 403
    assert submit(request_page, referer="https://unrelated.example.test/").status_code == 403
    assert submit(request_page, acknowledge_retention="").status_code == 400
    assert not AccountClosureRequest.objects.exists()


def test_disabled_mode_has_no_form_or_request_write(request_page, settings):
    member()
    settings.WEB_ACCOUNT_DELETION_ENABLED = False
    client, path, _ = request_page
    get = client.get(path, secure=True)
    assert get.status_code == 404
    assert b"<form" not in get.content
    assert submit(request_page).status_code == 404
    assert not AccountClosureRequest.objects.exists()


def test_throttles_without_writing_requests(request_page, monkeypatch):
    member()
    monkeypatch.setattr(AuthThrottle, "allow_request", lambda *_: False)
    response = submit(request_page)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"

    def unavailable(*_):
        raise ThrottleUnavailable()

    monkeypatch.setattr(AuthThrottle, "allow_request", unavailable)
    assert submit(request_page).status_code == 503
    assert not AccountClosureRequest.objects.exists()


def test_caps_payload_before_processing_credentials(request_page, settings):
    client, path, _ = request_page
    oversized = client.post(
        path,
        "current_password=" + "a" * settings.DATA_UPLOAD_MAX_MEMORY_SIZE,
        content_type="application/x-www-form-urlencoded",
    )
    assert oversized.status_code == 413
    assert oversized.headers["Cache-Control"] == "no-store, private"
    assert not AccountClosureRequest.objects.exists()
