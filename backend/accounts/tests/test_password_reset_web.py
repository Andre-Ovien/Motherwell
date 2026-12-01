from datetime import datetime, timedelta
from importlib import import_module
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import services
from accounts.models import AuthSession, User
from accounts.password_reset_web import COOKIE_NAME, SESSION_KEY
from core.crypto import decrypt_json, encrypt_json
from core.throttling import ThrottleUnavailable

pytestmark = pytest.mark.django_db(transaction=True)

PASSWORD = "Original-member-passphrase-28!"
REPLACEMENT = "Replacement-member-passphrase-93!"


def member(**changes):
    values = {
        "email": f"{uuid4()}@example.test",
        "email_verified_at": timezone.now(),
        **changes,
    }
    return User.objects.create_user(password=PASSWORD, **values)


def link(user, token=None):
    return (
        reverse("member_password_reset")
        + "?"
        + urlencode(
            {"user_id": str(user.pk), "token": token or default_token_generator.make_token(user)}
        )
    )


def recovery_store(client):
    store = import_module(settings.SESSION_ENGINE).SessionStore
    return store(session_key=client.cookies[COOKIE_NAME].value)


def open_form(client, user, token=None):
    clean = reverse("member_password_reset")
    response = client.get(link(user, token))
    assert response.status_code == 302 and response.url == clean
    return client.get(clean)


def submit(client, page, password=REPLACEMENT, confirm=None):
    return client.post(
        reverse("member_password_reset"),
        {
            "password": password,
            "password_confirm": password if confirm is None else confirm,
            "csrfmiddlewaretoken": page.context["csrf_token"],
        },
    )


def test_email_link_scrubs_query_and_uses_separate_encrypted_scoped_context():
    user = member()
    token = default_token_generator.make_token(user)
    browser = Client()
    staff_session = browser.session
    staff_session["unrelated_staff_context"] = "preserve"
    staff_session.save()
    original_staff_key = staff_session.session_key

    response = browser.get(link(user, token))
    clean = reverse("member_password_reset")
    assert response.status_code == 302 and response.url == clean
    assert token.encode() not in response.content
    cookie = response.cookies[COOKIE_NAME]
    assert cookie["path"] == clean
    assert cookie["httponly"] and cookie["secure"]
    assert cookie["samesite"] == "Lax" and cookie["max-age"] == 300
    assert COOKIE_NAME != settings.SESSION_COOKIE_NAME
    recovery = recovery_store(browser)
    encrypted = recovery[SESSION_KEY]
    assert token not in encrypted
    assert decrypt_json(encrypted)["token"] == token
    assert browser.session.session_key == original_staff_key
    assert browser.session["unrelated_staff_context"] == "preserve"

    page = browser.get(clean)
    assert page.status_code == 200
    assert token.encode() not in page.content and str(user.pk).encode() not in page.content
    assert f'action="{clean}"'.encode() in page.content
    assert page["Cache-Control"] == "no-store, private"
    assert page["Referrer-Policy"] == "no-referrer"
    assert page["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in page["Content-Security-Policy"]
    assert "form-action 'self'" in page["Content-Security-Policy"]
    assert "nonce-" in page["Content-Security-Policy"]


def test_success_hashes_password_revokes_all_sessions_and_never_signs_in():
    with override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.Argon2PasswordHasher"]):
        user = member()
        services.begin_login(user.email, PASSWORD)
        services.begin_login(user.email, PASSWORD)
        verified_at = user.email_verified_at
        browser = Client(enforce_csrf_checks=True)
        page = open_form(browser, user)
        assert page.status_code == 200
        response = submit(browser, page)
        assert response.status_code == 200
        assert b"Password updated." in response.content
        assert b"Return to the MotherWell app and sign in" in response.content
        user.refresh_from_db()
        assert user.password.startswith("argon2$")
        assert user.check_password(REPLACEMENT) and not user.check_password(PASSWORD)
        assert user.email_verified_at == verified_at
        assert AuthSession.objects.filter(user=user).count() == 2
        assert not AuthSession.objects.filter(user=user, revoked_at__isnull=True).exists()
        assert SESSION_KEY not in recovery_store(browser)
        assert "_auth_user_id" not in browser.session


def test_post_requires_csrf_even_with_a_valid_recovery_cookie():
    user = member()
    browser = Client(enforce_csrf_checks=True)
    assert open_form(browser, user).status_code == 200
    response = browser.post(
        reverse("member_password_reset"),
        {"password": REPLACEMENT, "password_confirm": REPLACEMENT},
    )
    assert response.status_code == 403
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_https_form_accepts_same_origin_and_rejects_cross_origin_post():
    user = member()
    browser = Client(enforce_csrf_checks=True)
    clean = reverse("member_password_reset")
    assert browser.get(link(user), secure=True).status_code == 302
    page = browser.get(clean, secure=True)
    body = {
        "password": REPLACEMENT,
        "password_confirm": REPLACEMENT,
        "csrfmiddlewaretoken": page.context["csrf_token"],
    }
    assert (
        browser.post(clean, body, secure=True, HTTP_ORIGIN="https://attacker.test").status_code
        == 403
    )
    response = browser.post(clean, body, secure=True, HTTP_ORIGIN="https://testserver")
    assert response.status_code == 200 and b"Password updated." in response.content


def test_reset_token_cannot_be_replayed_after_success():
    user = member()
    token = default_token_generator.make_token(user)
    browser = Client(enforce_csrf_checks=True)
    assert submit(browser, open_form(browser, user, token)).status_code == 200
    assert browser.get(reverse("member_password_reset")).status_code == 400
    replay = open_form(browser, user, token)
    assert replay.status_code == 400
    assert b"invalid or expired" in replay.content
    user.refresh_from_db()
    assert user.check_password(REPLACEMENT)


@pytest.mark.parametrize(
    "changes",
    [
        {"role": "care"},
        {"role": "clinical"},
        {"role": "admin"},
        {"is_active": False},
        {"email_verified_at": None},
    ],
)
def test_nonmember_disabled_and_unverified_accounts_cannot_use_member_reset(changes):
    user = member(**changes)
    browser = Client()
    page = open_form(browser, user)
    assert page.status_code == 400
    assert b"invalid or expired" in page.content
    user.refresh_from_db()
    assert user.check_password(PASSWORD)
    assert not AuthSession.objects.filter(user=user).exists()


def test_account_state_is_rechecked_before_password_mutation():
    user = member()
    browser = Client(enforce_csrf_checks=True)
    page = open_form(browser, user)
    assert page.status_code == 200
    User.objects.filter(pk=user.pk).update(role="care", is_staff=True)
    assert submit(browser, page).status_code == 400
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_expired_token_is_rejected_before_rendering_the_form():
    user = member()
    with patch.object(
        default_token_generator, "_now", return_value=datetime.now() - timedelta(hours=2)
    ):
        token = default_token_generator.make_token(user)
    page = open_form(Client(), user, token)
    assert page.status_code == 400 and b"<form" not in page.content


def test_expired_or_tampered_recovery_context_is_removed():
    user = member()
    for value in [
        "not-valid-ciphertext",
        encrypt_json(
            {
                "user_id": str(user.pk),
                "token": default_token_generator.make_token(user),
                "created": timezone.now().timestamp() - 301,
            }
        ),
    ]:
        browser = Client()
        assert open_form(browser, user).status_code == 200
        store = recovery_store(browser)
        store[SESSION_KEY] = value
        store.save()
        page = browser.get(reverse("member_password_reset"))
        assert page.status_code == 400
        assert SESSION_KEY not in recovery_store(browser)


def test_duplicate_unknown_and_malformed_link_parameters_are_scrubbed():
    user = member()
    token = default_token_generator.make_token(user)
    clean = reverse("member_password_reset")
    valid = urlencode({"user_id": str(user.pk), "token": token})
    for query in [
        valid + "&token=" + token,
        valid + "&redirect=https%3A%2F%2Fattacker.test",
        urlencode({"user_id": "not-a-uuid", "token": token}),
        urlencode({"user_id": str(user.pk), "token": "bad-token"}),
    ]:
        browser = Client()
        response = browser.get(clean + "?" + query)
        assert response.status_code == 302 and response.url == clean
        assert token.encode() not in response.content
        assert browser.get(clean).status_code == 400


@pytest.mark.parametrize(
    "password,confirm",
    [
        ("short", "short"),
        (REPLACEMENT, "mismatched-password-74!"),
        ("1234567890123", "1234567890123"),
        ("x" * 129, "x" * 129),
    ],
)
def test_invalid_passwords_do_not_change_credentials_or_echo_passwords(password, confirm):
    user = member()
    browser = Client(enforce_csrf_checks=True)
    page = open_form(browser, user)
    result = submit(browser, page, password, confirm)
    assert result.status_code == 400
    assert b'value="' + password.encode() + b'"' not in result.content
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_password_characters_are_preserved_without_whitespace_trimming():
    user = member()
    browser = Client(enforce_csrf_checks=True)
    replacement = "  Careful-new-passphrase-82!  "
    assert submit(browser, open_form(browser, user), replacement).status_code == 200
    user.refresh_from_db()
    assert user.check_password(replacement)
    assert not user.check_password(replacement.strip())


def test_throttled_link_still_redirects_to_clean_url_before_error_html():
    user = member()
    browser = Client()
    with patch("accounts.password_reset_web.AuthThrottle.allow_request", return_value=False):
        response = browser.get(link(user))
        assert response.status_code == 302 and response.url == reverse("member_password_reset")
        page = browser.get(response.url)
    assert page.status_code == 429 and page["Retry-After"] == "60"
    assert b"<form" not in page.content


def test_throttle_outage_has_generic_unavailable_response():
    browser = Client()
    with patch(
        "accounts.password_reset_web.AuthThrottle.allow_request", side_effect=ThrottleUnavailable
    ):
        response = browser.get(reverse("member_password_reset"))
    assert response.status_code == 503
    assert b"temporarily unavailable" in response.content


def test_post_with_unknown_or_duplicate_fields_cannot_reset_password():
    user = member()
    browser = Client()
    page = open_form(browser, user)
    response = browser.post(
        reverse("member_password_reset"),
        {
            "password": REPLACEMENT,
            "password_confirm": REPLACEMENT,
            "role": "admin",
            "csrfmiddlewaretoken": page.context["csrf_token"],
        },
    )
    assert response.status_code == 400
    duplicate = f"password={REPLACEMENT}&password={REPLACEMENT}&password_confirm={REPLACEMENT}"
    assert (
        browser.post(
            reverse("member_password_reset"),
            duplicate,
            content_type="application/x-www-form-urlencoded",
        ).status_code
        == 400
    )
    user.refresh_from_db()
    assert user.check_password(PASSWORD)
