from datetime import timedelta
from uuid import uuid4

import pyotp
import pytest
from django.contrib.sessions.models import Session
from django.db import IntegrityError, OperationalError
from django.test import Client
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from accounts import services
from accounts.models import AuthSession, MFAChallenge, MFADevice, User
from core.crypto import decrypt_json, encrypt_json
from core.tasks import cleanup_expired_records
from core.throttling import ThrottleUnavailable
from staff_dashboard.common import STAFF_AUTH_SESSION_KEY, STAFF_LAST_SEEN_KEY
from staff_dashboard.tests.helpers import PASSWORD, staff_client

pytestmark = pytest.mark.django_db(transaction=True)


def actor(role="care"):
    return User.objects.create_user(
        email=f"{uuid4()}@example.test",
        password=PASSWORD,
        role=role,
        email_verified_at=timezone.now(),
    )


def test_anonymous_and_django_password_only_sessions_cannot_enter_staff_workspace():
    user = actor()
    client = Client()
    assert client.get("/staff/").url == "/staff/login/"
    client.force_login(user)
    assert client.get("/staff/").url == "/staff/login/"
    assert "_auth_user_id" not in client.session


def test_member_credentials_cannot_create_staff_challenge_or_browser_session():
    user = actor("member")
    client = Client()
    response = client.post("/staff/login/", {"email": user.email, "password": PASSWORD})
    assert response.status_code == 400 and b"Sign-in failed" in response.content
    assert not AuthSession.objects.exists() and not MFAChallenge.objects.exists()
    assert client.get("/staff/mfa/").url == "/staff/login/"


def test_real_mfa_login_rotates_session_and_never_exposes_raw_credentials():
    user = actor()
    secret = pyotp.random_base32()
    MFADevice.objects.create(user=user, secret_ciphertext=encrypt_json({"secret": secret}))
    client = Client()
    client.get("/staff/login/")
    session = client.session
    session["synthetic_marker"] = "prelogin"
    session.save()
    old_key = session.session_key
    result = client.post(
        "/staff/login/",
        {"email": user.email, "password": PASSWORD, "next": "https://attacker.example.test/"},
    )
    assert result.url == "/staff/mfa/" and "_auth_user_id" not in client.session
    assert old_key != client.session.session_key
    encrypted = client.session["staff_pending_mfa"]
    assert "mwc_" not in encrypted and decrypt_json(encrypted)["challenge"].startswith("mwc_")
    mfa_key = client.session.session_key
    result = client.post("/staff/mfa/", {"code": pyotp.TOTP(secret).now()})
    assert result.url == "/staff/" and mfa_key != client.session.session_key
    auth = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])
    assert auth.channel == "browser" and auth.mfa_verified_at
    assert auth.access_expires_at == auth.refresh_expires_at
    assert "staff_pending_mfa" not in client.session
    assert not {"access", "refresh", "token"} & client.session.keys()
    html = client.get("/staff/")
    assert html.status_code == 200 and b"mwa_" not in html.content and b"mwr_" not in html.content
    cookie = result.cookies["motherwell_staff_session"]
    assert (
        cookie["httponly"]
        and cookie["secure"]
        and cookie["samesite"] == "Strict"
        and cookie["path"] == "/staff/"
    )


def test_repeated_bad_mfa_codes_are_durably_bounded():
    user = actor()
    MFADevice.objects.create(
        user=user, secret_ciphertext=encrypt_json({"secret": pyotp.random_base32()})
    )
    client = Client()
    client.post("/staff/login/", {"email": user.email, "password": PASSWORD})
    for _ in range(6):
        assert client.post("/staff/mfa/", {"code": "not-a-code"}).status_code == 400
    assert MFAChallenge.objects.get().attempts == 0  # Malformed input never reaches OTP work.
    secret = decrypt_json(MFADevice.objects.get().secret_ciphertext)["secret"]
    current = pyotp.TOTP(secret).now()
    wrong = "000000" if current != "000000" else "111111"
    for _ in range(6):
        assert client.post("/staff/mfa/", {"code": wrong}).status_code == 400
    challenge = MFAChallenge.objects.get()
    assert challenge.attempts == 5 and challenge.consumed_at and not AuthSession.objects.exists()


def test_browser_and_api_authentication_channels_are_isolated():
    user = actor()
    secret = pyotp.random_base32()
    MFADevice.objects.create(user=user, secret_ciphertext=encrypt_json({"secret": secret}))
    challenge = services.begin_login(user.email, PASSWORD)
    issued = services.verify_mfa(
        challenge["challenge"], pyotp.TOTP(secret).now(), channel="browser"
    )
    api = APIClient()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {issued.access}")
    assert api.get("/api/v1/messaging/conversations/").status_code == 401
    with pytest.raises(AuthenticationFailed):
        services.rotate_session(issued.refresh)
    client = Client()
    client.force_login(user)
    session = client.session
    ordinary = AuthSession.objects.create(
        user=user,
        access_digest="synthetic-access",
        refresh_digest="synthetic-refresh",
        access_expires_at=timezone.now() + timedelta(minutes=15),
        refresh_expires_at=timezone.now() + timedelta(hours=1),
        mfa_verified_at=timezone.now(),
    )
    session[STAFF_AUTH_SESSION_KEY] = str(ordinary.pk)
    session[STAFF_LAST_SEEN_KEY] = timezone.now().timestamp()
    session.save()
    assert client.get("/staff/").url == "/staff/login/"


@pytest.mark.parametrize(
    "change",
    ["revoked", "inactive", "unverified", "member_role", "password", "hard_expiry", "idle"],
)
def test_staff_access_ends_on_current_security_or_session_changes(change):
    user = actor()
    client = staff_client(user)
    auth = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])
    if change == "revoked":
        AuthSession.objects.filter(pk=auth.pk).update(revoked_at=timezone.now())
    elif change == "inactive":
        User.objects.filter(pk=user.pk).update(is_active=False)
    elif change == "unverified":
        User.objects.filter(pk=user.pk).update(email_verified_at=None)
    elif change == "member_role":
        User.objects.filter(pk=user.pk).update(role="member")
    elif change == "password":
        user.set_password("New-synthetic-password-483!")
        user.save(update_fields=["password"])
    elif change == "hard_expiry":
        AuthSession.objects.filter(pk=auth.pk).update(
            access_expires_at=timezone.now() - timedelta(seconds=2),
            refresh_expires_at=timezone.now() - timedelta(seconds=1),
        )
    else:
        session = client.session
        session[STAFF_LAST_SEEN_KEY] = timezone.now().timestamp() - 1201
        session.save()
    response = client.get("/staff/")
    assert response.status_code == 302 and response.url == "/staff/login/"
    assert "_auth_user_id" not in client.session


def test_csrf_and_post_only_logout_preserve_session_until_valid_submission():
    user = actor()
    client = staff_client(user, enforce_csrf_checks=True)
    auth_id = client.session[STAFF_AUTH_SESSION_KEY]
    assert client.get("/staff/logout/").status_code == 405
    assert client.post("/staff/logout/").status_code == 403
    assert AuthSession.objects.get(pk=auth_id).revoked_at is None
    page = client.get("/staff/")
    result = client.post("/staff/logout/", {"csrfmiddlewaretoken": page.context["csrf_token"]})
    assert result.status_code == 302 and result.url == "/staff/login/"
    assert AuthSession.objects.get(pk=auth_id).revoked_at
    assert result["Clear-Site-Data"] == '"cache"'


def test_csrf_protects_password_and_mfa_stages_and_security_headers():
    client = Client(enforce_csrf_checks=True)
    assert (
        client.post(
            "/staff/login/", {"email": "synthetic@example.test", "password": PASSWORD}
        ).status_code
        == 403
    )
    assert client.post("/staff/mfa/", {"code": "123456"}).status_code == 403
    page = client.get("/staff/login/")
    assert page["Cache-Control"] == "no-store, private"
    assert "frame-ancestors 'none'" in page["Content-Security-Policy"]
    assert "form-action 'self'" in page["Content-Security-Policy"]
    assert page["Referrer-Policy"] == "same-origin"
    assert "Cookie" in page["Vary"] and page["X-Request-ID"]


def test_staff_referrer_policy_supports_same_origin_forms_and_rejects_opaque_or_cross_origin_posts():
    client = Client(enforce_csrf_checks=True)
    page = client.get("/staff/login/", secure=True)
    data = {
        "email": "synthetic-missing@example.test",
        "password": PASSWORD,
        "csrfmiddlewaretoken": page.context["csrf_token"],
    }
    for origin in ("null", "https://attacker.example.test"):
        assert (
            client.post("/staff/login/", data, secure=True, HTTP_ORIGIN=origin).status_code == 403
        )
    response = client.post("/staff/login/", data, secure=True, HTTP_ORIGIN="https://testserver")
    assert response.status_code == 400 and b"Sign-in failed" in response.content
    assert client.get("/api/v1/messaging/conversations/").get("Referrer-Policy") == "no-referrer"


def test_auth_limiter_outage_fails_closed_without_exposing_credentials(monkeypatch):
    def unavailable(*_):
        raise ThrottleUnavailable()

    monkeypatch.setattr("staff_dashboard.auth.AuthThrottle.allow_request", unavailable)
    response = Client().post(
        "/staff/login/", {"email": "secret@example.test", "password": PASSWORD}
    )
    assert response.status_code == 503 and PASSWORD.encode() not in response.content


def test_staff_form_body_limit_and_corrupt_pending_challenge_fail_safely():
    client = Client()
    assert (
        client.post(
            "/staff/login/",
            b"x" * (64 * 1024 + 1),
            content_type="application/x-www-form-urlencoded",
        ).status_code
        == 413
    )
    session = client.session
    session["staff_pending_mfa"] = "invalid ciphertext"
    session.save()
    response = client.post("/staff/mfa/", {"code": "123456"})
    assert response.status_code == 302 and response.url == "/staff/login/"


def test_expired_browser_session_cleanup_is_bounded():
    now = timezone.now()
    Session.objects.bulk_create(
        [
            Session(
                session_key=f"synthetic-{number:05}",
                session_data="",
                expire_date=now - timedelta(days=1),
            )
            for number in range(505)
        ]
    )
    live = Session.objects.create(
        session_key="synthetic-current", session_data="", expire_date=now + timedelta(hours=1)
    )
    cleanup_expired_records()
    assert Session.objects.filter(expire_date__lt=now).count() == 5
    assert Session.objects.filter(pk=live.pk).exists()


@pytest.mark.parametrize(
    ("exception", "expected"), [(OperationalError, 503), (IntegrityError, 409)]
)
def test_expected_database_failures_have_safe_dashboard_responses(monkeypatch, exception, expected):
    client = staff_client(actor())

    def unavailable(*_):
        raise exception("Synthetic protected SQL text token=never-render")

    monkeypatch.setattr("staff_dashboard.common.APIThrottle.allow_request", unavailable)
    response = client.get("/staff/")
    assert response.status_code == expected and b"never-render" not in response.content
    if expected == 503:
        assert response["Retry-After"] == "5"


def test_remembered_local_host_requires_matching_password_device_and_loopback(settings):
    from staff_dashboard.local_host_login import COOKIE

    user = actor()
    other = actor()
    settings.LOCAL_DEVELOPMENT = True
    settings.LOCAL_REMEMBERED_STAFF_IDS = {str(user.pk), str(other.pk)}
    secret = pyotp.random_base32()
    device = MFADevice.objects.create(user=user, secret_ciphertext=encrypt_json({"secret": secret}))
    client = Client(HTTP_HOST="localhost")

    def login(who=user, password=PASSWORD, **options):
        return client.post("/staff/login/", {"email": who.email, "password": password}, **options)

    assert login().url == "/staff/mfa/"
    result = client.post("/staff/mfa/", {"code": pyotp.TOTP(secret).now()})
    assert result.url == "/staff/" and result.cookies[COOKIE]["httponly"]
    assert result.cookies[COOKIE]["samesite"] == "Strict"
    verified = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY]).mfa_verified_at
    client.post("/staff/logout/")
    assert login(password="incorrect").status_code == 400
    assert login(other).url == "/staff/mfa/"
    device.refresh_from_db()
    device.last_used_step += 1
    device.save(update_fields=["last_used_step", "updated_at"])
    assert login(REMOTE_ADDR="192.0.2.1").url == "/staff/mfa/"
    assert login(HTTP_HOST="testserver").url == "/staff/mfa/"
    settings.LOCAL_DEVELOPMENT = False
    assert login().url == "/staff/mfa/"
    settings.LOCAL_DEVELOPMENT = True
    assert login().url == "/staff/"
    assert (
        AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY]).mfa_verified_at
        == verified
    )
    client.post("/staff/logout/")
    device.refresh_from_db()
    device.secret_ciphertext = encrypt_json({"secret": pyotp.random_base32()})
    device.save()
    assert login().url == "/staff/mfa/"


def test_local_presentation_host_needs_only_its_password_on_this_mac(settings):
    host, other = actor(), actor()
    settings.LOCAL_DEVELOPMENT = True
    settings.LOCAL_PASSWORD_DEMO_STAFF_ID = str(host.pk)
    credentials = {"email": host.email, "password": PASSWORD}
    client = Client(HTTP_HOST="localhost")
    assert client.post("/staff/login/", dict(credentials, password="mistyped")).status_code == 400
    assert client.post("/staff/login/", credentials).url == "/staff/"
    session = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])
    assert session.local_password_login and session.mfa_verified_at is None
    assert client.get("/staff/").status_code == 200
    assert client.post("/staff/logout/").status_code == 302
    assert (
        Client(HTTP_HOST="localhost")
        .post("/staff/login/", dict(credentials, email=other.email))
        .url
        == "/staff/mfa/"
    )
    assert (
        Client(HTTP_HOST="localhost", REMOTE_ADDR="192.0.2.20")
        .post("/staff/login/", credentials)
        .url
        == "/staff/mfa/"
    )
    assert services.begin_login(host.email, PASSWORD)["mfa_required"]
    settings.LOCAL_DEVELOPMENT = False
    assert Client(HTTP_HOST="localhost").post("/staff/login/", credentials).url == "/staff/mfa/"


def test_temporary_local_admin_can_sign_in_and_use_account_administration(settings):
    admin, other_admin = actor("admin"), actor("admin")
    settings.LOCAL_DEVELOPMENT = True
    settings.LOCAL_PASSWORD_DEMO_ADMIN_ID = str(admin.pk)
    credentials = {"email": admin.email, "password": PASSWORD}
    client = Client(HTTP_HOST="localhost")

    assert client.post("/staff/login/", dict(credentials, password="mistyped")).status_code == 400
    assert (
        client.post("/staff/login/", dict(credentials, email=other_admin.email)).url
        == "/staff/mfa/"
    )
    assert client.post("/staff/login/", credentials).url == "/staff/"
    session = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])
    assert session.user == admin and session.channel == "browser"
    assert session.local_password_login and session.mfa_verified_at is None
    assert client.get("/staff/administration/accounts/invite/").status_code == 200


def test_temporary_local_admin_still_needs_mfa_outside_direct_local_web_login(settings):
    admin = actor("admin")
    settings.LOCAL_DEVELOPMENT = True
    settings.LOCAL_PASSWORD_DEMO_ADMIN_ID = str(admin.pk)
    credentials = {"email": admin.email, "password": PASSWORD}
    client = Client(HTTP_HOST="localhost")

    for options in (
        {"HTTP_HOST": "testserver"},
        {"REMOTE_ADDR": "192.0.2.20"},
        {"HTTP_FORWARDED": "for=192.0.2.20"},
        {"HTTP_X_FORWARDED_FOR": "192.0.2.20"},
    ):
        assert client.post("/staff/login/", credentials, **options).url == "/staff/mfa/"
    api = APIClient(HTTP_HOST="localhost")
    response = api.post("/api/v1/auth/login/", credentials, format="json")
    assert response.status_code == 200 and response.json()["mfa_required"] is True
    settings.LOCAL_DEVELOPMENT = False
    assert client.post("/staff/login/", credentials).url == "/staff/mfa/"
    assert not AuthSession.objects.exists()


@pytest.mark.parametrize("change", [{"is_active": False}, {"email_verified_at": None}])
def test_temporary_local_admin_requires_an_active_verified_account(settings, change):
    admin = actor("admin")
    User.objects.filter(pk=admin.pk).update(**change)
    settings.LOCAL_DEVELOPMENT = True
    settings.LOCAL_PASSWORD_DEMO_ADMIN_ID = str(admin.pk)
    client = Client(HTTP_HOST="localhost")
    response = client.post("/staff/login/", {"email": admin.email, "password": PASSWORD})
    assert response.status_code == 400
    assert not AuthSession.objects.exists()


@pytest.mark.parametrize("change", ["disabled", "remote", "forwarded"])
def test_temporary_local_admin_session_cannot_outlive_its_restrictions(settings, change):
    admin = actor("admin")
    settings.LOCAL_DEVELOPMENT = True
    settings.LOCAL_PASSWORD_DEMO_ADMIN_ID = str(admin.pk)
    client = Client(HTTP_HOST="localhost")
    credentials = {"email": admin.email, "password": PASSWORD}
    assert client.post("/staff/login/", credentials).url == "/staff/"
    session = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])

    options = {}
    if change == "disabled":
        settings.LOCAL_PASSWORD_DEMO_ADMIN_ID = ""
    elif change == "remote":
        options["REMOTE_ADDR"] = "192.0.2.20"
    else:
        options["HTTP_X_FORWARDED_FOR"] = "192.0.2.20"
    assert client.get("/staff/administration/accounts/invite/", **options).url == "/staff/login/"
    session.refresh_from_db()
    assert session.revoked_at is not None
