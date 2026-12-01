from urllib.parse import urlencode
from uuid import uuid4

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.administration import invite_staff
from accounts.models import User
from core.crypto import decrypt_json, encrypt_json
from core.models import OutboxEvent
from core.outbox import claim_batch, deliver
from core.public_urls import staff_origin
from staff_dashboard.password_setup import SESSION_KEY

pytestmark = pytest.mark.django_db(transaction=True)


def invite():
    admin = User.objects.create_user(
        email=f"{uuid4()}@example.test", role="admin", email_verified_at=timezone.now()
    )
    target = invite_staff(
        actor=admin,
        email=f"{uuid4()}@example.test",
        first_name="Staff",
        last_name="Person",
        role="care",
    )
    event = OutboxEvent.objects.get(topic="accounts.reset_password")
    data = decrypt_json(event.payload_ciphertext)
    return target, event, data


def test_setup_link_uses_fixed_staff_origin_and_scrubs_token_before_form():
    target, _, data = invite()
    deliver(claim_batch()[0])
    assert "https://testserver/staff/set-password/?" in mail.outbox[0].body
    client = Client(enforce_csrf_checks=True)
    url = reverse("staff_dashboard:password_setup")
    response = client.get(url + "?" + urlencode({"user_id": target.pk, "token": data["token"]}))
    assert response.status_code == 302 and response.url == url
    assert response["Referrer-Policy"] == "no-referrer"
    assert data["token"] not in client.session[SESSION_KEY]
    page = client.get(url)
    assert page.status_code == 200 and data["token"].encode() not in page.content
    assert page["Cache-Control"] == "no-store, private"
    assert (
        client.post(
            url,
            {"password": "New-staff-password-983!", "password_confirm": "New-staff-password-983!"},
        ).status_code
        == 403
    )
    response = client.post(
        url,
        {
            "password": "New-staff-password-983!",
            "password_confirm": "New-staff-password-983!",
            "csrfmiddlewaretoken": page.context["csrf_token"],
        },
    )
    assert response.status_code == 302 and response.url == reverse("staff_dashboard:login")
    target.refresh_from_db()
    assert target.email_verified_at and target.check_password("New-staff-password-983!")
    assert SESSION_KEY not in client.session
    replay = client.get(
        url + "?" + urlencode({"user_id": target.pk, "token": data["token"]}), follow=True
    )
    assert replay.status_code == 200
    failed = client.post(
        url,
        {
            "password": "Another-staff-password-983!",
            "password_confirm": "Another-staff-password-983!",
            "csrfmiddlewaretoken": replay.context["csrf_token"],
        },
    )
    assert failed.status_code == 400
    target.refresh_from_db()
    assert target.check_password("New-staff-password-983!")


def test_expired_or_malformed_setup_state_has_generic_response_and_scrubbed_query():
    target, _, data = invite()
    client = Client()
    url = reverse("staff_dashboard:password_setup")
    result = client.get(
        url
        + "?"
        + urlencode(
            {"user_id": target.pk, "token": data["token"], "redirect": "https://attacker.test"}
        )
    )
    assert (
        result.status_code == 302
        and result.url == url
        and result["Referrer-Policy"] == "no-referrer"
    )
    assert client.get(url).status_code == 400
    session = client.session
    session[SESSION_KEY] = encrypt_json(
        {
            "user_id": str(target.pk),
            "token": data["token"],
            "created": timezone.now().timestamp() - 301,
        }
    )
    session.save()
    assert client.get(url).status_code == 400 and SESSION_KEY not in client.session


@pytest.mark.parametrize(
    "value",
    [
        "http://testserver",
        "https://attacker.test",
        "https://user@testserver",
        "https://testserver/other",
        "https://testserver?query=1",
        "https://testserver:8443",
    ],
)
def test_staff_origin_rejects_untrusted_or_ambiguous_links(value):
    with pytest.raises(ValueError):
        staff_origin(value, ["testserver"])
