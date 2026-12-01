"""Care alerts use the real staff MFA session and the current member assignment."""

import hashlib
import hmac
import json
from uuid import uuid4

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import CareAssignment
from staff_dashboard.common import STAFF_LAST_SEEN_KEY
from staff_dashboard.tests.test_messages_proxy import (
    SERVICE_KEY,
    _headers,
    _Reply,
    _setup,
    _user,
)

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def queue_config(settings):
    settings.DASHBOARD_MESSAGES_RELAY_ORIGIN = "http://127.0.0.1:59991"
    settings.MESSAGING_SERVICE_SHARED_SECRET = SERVICE_KEY


def test_notice_scope_signature_destination_and_background_idle(monkeypatch, queue_config):
    staff, member, _assignment, client, session = _setup()
    other_staff, other_member = _user(), _user("member")
    CareAssignment.objects.create(staff=other_staff, member=other_member)
    conversation = str(uuid4())

    class Relay:
        def open(self, req, *, timeout):
            assert timeout == 3
            assert req.full_url == "http://127.0.0.1:59991/internal/dashboard/care-requests"
            payload = json.loads(req.data)
            eligible = [str(member.pk)]
            assert payload["members"] == eligible
            assert payload["staff"] == str(staff.pk)
            message = json.dumps(
                [payload["issued"], str(staff.pk), eligible, None], separators=(",", ":")
            ).encode()
            signature = hmac.new(
                SERVICE_KEY.encode(), b"care-requests.v1\0" + message, hashlib.sha256
            ).hexdigest()
            assert (
                dict((k.lower(), v) for k, v in req.header_items())["x-motherwell-pickup-signature"]
                == signature
            )
            return _Reply(
                {
                    "remaining": 1,
                    "requests": [
                        {
                            "id": conversation,
                            "member_id": str(member.pk),
                            "requested_at": "2026-11-22T12:00:00.000Z",
                            "urgent": True,
                        }
                    ],
                }
            )

    monkeypatch.setattr("staff_dashboard.care_requests.build_opener", lambda *_args: Relay())
    before = client.session[STAFF_LAST_SEEN_KEY]
    url = reverse("staff_dashboard:care_requests_poll")
    assert Client().get(url).status_code == 302
    assert client.get(url).status_code == 401
    response = client.get(url, **_headers(session))
    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    body = response.json()
    assert body["count"] == 1 and body["next"] is None
    assert body["requests"] == [
        {
            "id": conversation,
            "name": member.first_name,
            "urgent": True,
            "requested_at": "2026-11-22T12:00:00+00:00",
            "url": f"/staff/?member={member.pk}&conversation={conversation}#care-messaging",
        }
    ]
    assert client.session[STAFF_LAST_SEEN_KEY] == before
    page = client.get(reverse("staff_dashboard:notifications"))
    assert b"Urgent care request" in page.content
    assert str(other_member.pk).encode() not in page.content


def test_revocation_during_read_fails_closed_and_next_poll_has_no_alerts(monkeypatch, queue_config):
    _, member, assignment, client, session = _setup()

    def batch(_actor, member_ids, _cursor):
        assert member_ids == [str(member.pk)]
        CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
        return 0, []

    monkeypatch.setattr("staff_dashboard.care_requests._batch", batch)
    url = reverse("staff_dashboard:care_requests_poll")
    assert client.get(url, **_headers(session)).status_code == 503
    assert client.get(url, **_headers(session)).json() == {"count": 0, "requests": [], "next": None}


def test_rejected_binding_or_expired_idle_session_cannot_read_queue(monkeypatch, settings):
    _staff, _member, _assignment, client, session = _setup()

    def unexpected(*_args):
        pytest.fail("An unverified browser reached the relay.")

    monkeypatch.setattr("staff_dashboard.care_requests._batch", unexpected)
    settings.STAFF_IDLE_TIMEOUT_SECONDS = 60
    url = reverse("staff_dashboard:care_requests_poll")
    assert client.get(url, HTTP_X_MOTHERWELL_BROWSER_BINDING="different-browser").status_code == 401
    state = client.session
    state[STAFF_LAST_SEEN_KEY] -= 61
    state.save()
    assert client.get(url, **_headers(session)).status_code == 302
