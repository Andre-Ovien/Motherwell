"""Desktop-only presentation does not replace staff authorization or affect APIs."""

from uuid import uuid4

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import AuthSession, CareAssignment, User
from core.crypto import encrypt_json
from crisis.models import Concern
from staff_dashboard.common import STAFF_AUTH_SESSION_KEY
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db(transaction=True)

DESKTOP_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15"
)
PHONE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
)
MOBILE_UAS = [
    PHONE_UA,
    (
        "Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X) "
        "AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1"
    ),
    (
        "Mozilla/5.0 (Linux; Android 15; Pixel 9) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Linux; Android 14; SM-X710) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    ),
]


def _assert_desktop_required(response):
    assert response.status_code == 403
    assert b"desktop" in response.content.lower()
    assert b'type="password"' not in response.content
    assert b'name="password"' not in response.content
    assert "no-store" in response["Cache-Control"]
    assert "default-src 'none'" in response["Content-Security-Policy"]


@pytest.mark.parametrize("user_agent", MOBILE_UAS, ids=["iphone", "ipad", "android", "tablet"])
def test_mobile_and_tablet_requests_cannot_reach_staff_signin_or_workspace(user_agent):
    client = Client()
    for route in (
        "staff_dashboard:login",
        "staff_dashboard:mfa",
        "staff_dashboard:home",
        "staff_dashboard:enrollment_list",
        "staff_dashboard:care_checkins",
        "staff_dashboard:admin_accounts",
    ):
        _assert_desktop_required(client.get(reverse(route), HTTP_USER_AGENT=user_agent))
    _assert_desktop_required(
        client.post(
            reverse("staff_dashboard:login"),
            {"email": "synthetic-nobody@example.test", "password": "synthetic-unused-password"},
            HTTP_USER_AGENT=user_agent,
        )
    )
    assert AuthSession.objects.count() == 0


def test_mobile_client_hint_blocks_staff_even_with_a_desktop_style_user_agent():
    _assert_desktop_required(
        Client().get(
            reverse("staff_dashboard:login"),
            HTTP_USER_AGENT=DESKTOP_UA,
            HTTP_SEC_CH_UA_MOBILE="?1",
        )
    )


def test_desktop_signin_is_available_but_desktop_identity_grants_no_staff_access():
    client = Client()
    signin = client.get(
        reverse("staff_dashboard:login"),
        HTTP_USER_AGENT=DESKTOP_UA,
        HTTP_SEC_CH_UA_MOBILE="?0",
    )
    assert signin.status_code == 200
    assert b'type="password"' in signin.content
    protected = client.get(reverse("staff_dashboard:home"), HTTP_USER_AGENT=DESKTOP_UA)
    assert protected.status_code == 302
    assert protected.url == reverse("staff_dashboard:login")


def test_mobile_gate_withholds_records_without_revoking_an_existing_desktop_session():
    actor = User.objects.create_user(
        email=f"desktop-care-{uuid4()}@example.test",
        role="care",
        first_name="Synthetic care staff",
        email_verified_at=timezone.now(),
    )
    member = User.objects.create_user(
        email=f"desktop-member-{uuid4()}@example.test",
        role="member",
        first_name="Protected synthetic desktop member",
        email_verified_at=timezone.now(),
    )
    CareAssignment.objects.create(staff=actor, member=member)
    concern = Concern.objects.create(
        member=member,
        origin="member",
        submission_id=uuid4(),
        payload_digest="synthetic-desktop-only",
        report_ciphertext=encrypt_json({"details": "Protected synthetic desktop report"}),
        priority="urgent",
    )
    client = staff_client(actor)
    backing_id = client.session[STAFF_AUTH_SESSION_KEY]
    session_key = client.session.session_key
    initial = client.get(reverse("staff_dashboard:home"), HTTP_USER_AGENT=DESKTOP_UA)
    assert initial.status_code == 200
    assert member.first_name.encode() in initial.content

    for path in (
        reverse("staff_dashboard:home"),
        reverse("staff_dashboard:care_concern", args=[concern.pk]),
    ):
        blocked = client.get(path, HTTP_USER_AGENT=PHONE_UA)
        _assert_desktop_required(blocked)
        assert member.first_name.encode() not in blocked.content
        assert b"Protected synthetic desktop report" not in blocked.content
        assert b"csrfmiddlewaretoken" not in blocked.content

    assert client.session.session_key == session_key
    assert client.session[STAFF_AUTH_SESSION_KEY] == backing_id
    assert AuthSession.objects.get(pk=backing_id).revoked_at is None
    resumed = client.get(reverse("staff_dashboard:home"), HTTP_USER_AGENT=DESKTOP_UA)
    assert resumed.status_code == 200
    assert member.first_name.encode() in resumed.content


def test_mobile_restriction_is_confined_to_staff_and_leaves_public_and_api_routes_unchanged():
    client = Client()
    public = client.get("/health/live/", HTTP_USER_AGENT=PHONE_UA)
    assert public.status_code == 200
    assert b"desktop" not in public.content.lower()

    desktop_api = client.get("/api/v1/auth/me/", HTTP_USER_AGENT=DESKTOP_UA)
    mobile_api = client.get("/api/v1/auth/me/", HTTP_USER_AGENT=PHONE_UA)
    assert desktop_api.status_code in {401, 403}
    assert mobile_api.status_code == desktop_api.status_code
    desktop_error, mobile_error = desktop_api.json(), mobile_api.json()
    desktop_error.pop("request_id", None)
    mobile_error.pop("request_id", None)
    assert mobile_error == desktop_error
    assert b"desktop" not in mobile_api.content.lower()
