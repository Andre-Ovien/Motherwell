"""Synthetic browser-session boundaries for the ciphertext-only relay adapter."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email.message import Message
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.db import OperationalError, connection, connections, transaction
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from accounts.models import AuthSession, CareAssignment, User
from core.models import AuditEvent
from messaging.models import CareTeamTranscriptEntry
from staff_dashboard.care_transcript import _store_entries
from staff_dashboard.common import STAFF_AUTH_SESSION_KEY
from staff_dashboard.messages_delegation import (
    browser_binding,
    issue_browser_delegation,
    verify_browser_delegation,
)
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db(transaction=True)
SERVICE_KEY = "synthetic-dashboard-bridge-service-key-for-tests-only"


@pytest.fixture(autouse=True)
def relay_config(settings):
    settings.DASHBOARD_MESSAGES_RELAY_ORIGIN = "http://127.0.0.1:59991"
    settings.MESSAGING_SERVICE_SHARED_SECRET = SERVICE_KEY


def _user(role="care"):
    return User.objects.create_user(
        email=f"dashboard-cipher-proxy-{uuid4()}@example.test",
        role=role,
        first_name="Synthetic protected name",
        email_verified_at=timezone.now(),
    )


def _setup(*, csrf=False):
    actor, member = _user(), _user("member")
    assignment = CareAssignment.objects.create(staff=actor, member=member)
    client = staff_client(actor, enforce_csrf_checks=csrf)
    session = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])
    return actor, member, assignment, client, session


def _bootstrap(member):
    return reverse("staff_dashboard:messages_bootstrap", args=[member.pk])


def _proxy(member, path="identity"):
    return reverse("staff_dashboard:messages_proxy", args=[member.pk, path])


def _headers(session):
    return {
        "HTTP_X_MOTHERWELL_BROWSER_BINDING": browser_binding(session),
        "HTTP_X_MOTHERWELL_DEVICE_ID": "synthetic-endpoint-1",
    }


class _Reply:
    def __init__(self, value=None, *, status=200, raw=None, content_type="application/json"):
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = content_type
        self.raw = raw if raw is not None else json.dumps(value or {"opaque": True}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        pass

    def read(self, limit):
        return self.raw[:limit]


def _capture(monkeypatch, reply=None):
    calls = []

    class Opener:
        def open(self, request, *, timeout):
            calls.append((request, timeout))
            return reply or _Reply()

    monkeypatch.setattr("staff_dashboard.messaging.build_opener", lambda *_handlers: Opener())
    return calls


def test_bootstrap_requires_original_rendered_mfa_binding_and_returns_no_credentials():
    actor, member, _assignment, client, session = _setup()
    home = client.get(reverse("staff_dashboard:home"), {"member": member.pk})
    assert home.status_code == 200
    assert home.context["staff_messaging_browser_binding"] == browser_binding(session)
    assert home.context["staff_messaging_actor_id"] == str(actor.pk)
    assert client.get(_bootstrap(member)).status_code == 401
    response = client.get(_bootstrap(member), **_headers(session))
    assert response.status_code == 200
    assert response.json() == {
        "actor_id": str(actor.pk),
        "member_id": str(member.pk),
        "browser_binding": browser_binding(session),
        "relay_base": _proxy(member, "identity").removesuffix("identity"),
    }
    assert b"mwa_brdg_" not in response.content
    assert b"59991" not in response.content
    assert actor.email.encode() not in response.content
    assert "no-store" in response["Cache-Control"]


def test_password_only_session_and_unassigned_administrator_cannot_bootstrap():
    actor, member = _user(), _user("member")
    CareAssignment.objects.create(staff=actor, member=member)
    client = Client()
    client.force_login(actor)
    assert client.get(_bootstrap(member)).status_code == 401
    administrator = _user("admin")
    client = staff_client(administrator)
    session = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])
    assert client.get(_bootstrap(member), **_headers(session)).status_code == 403


def test_an_old_page_cannot_borrow_a_replacement_browser_cookie():
    actor, member, _assignment, _client, old_session = _setup()
    replacement = staff_client(actor)
    new_session = AuthSession.objects.get(pk=replacement.session[STAFF_AUTH_SESSION_KEY])
    assert old_session.pk != new_session.pk
    assert replacement.get(_bootstrap(member), **_headers(old_session)).status_code == 401
    assert replacement.get(_proxy(member), **_headers(old_session)).status_code == 401
    assert replacement.get(_bootstrap(member), **_headers(new_session)).status_code == 200


@pytest.mark.parametrize("revoke", ["assignment", "session"])
def test_bootstrap_and_proxy_recheck_revocation_before_any_upstream_request(monkeypatch, revoke):
    _actor, member, assignment, client, session = _setup()
    calls = _capture(monkeypatch)
    assert client.get(_bootstrap(member), **_headers(session)).status_code == 200
    if revoke == "assignment":
        CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    else:
        AuthSession.objects.filter(pk=session.pk).update(revoked_at=timezone.now())
    for url in (_bootstrap(member), _proxy(member)):
        assert client.get(url, **_headers(session)).status_code in (401, 403)
    assert calls == []


def test_proxy_mutations_require_csrf_and_forward_only_generated_server_authorization(monkeypatch):
    actor, member, _assignment, client, session = _setup(csrf=True)
    calls = _capture(monkeypatch)
    url = _proxy(member, "keys/query")
    body = {"request": {"device_keys": {}}}
    headers = {**_headers(session), "HTTP_AUTHORIZATION": "Bearer synthetic-browser-supplied"}
    denied = client.post(url, body, content_type="application/json", **headers)
    assert denied.status_code == 403
    assert calls == []

    home = client.get(reverse("staff_dashboard:home"), {"member": member.pk})
    allowed = client.post(
        url,
        body,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=str(home.context["csrf_token"]),
        **headers,
    )
    assert allowed.status_code == 200
    assert len(calls) == 1
    request, timeout = calls[0]
    assert timeout == 8
    assert request.full_url == "http://127.0.0.1:59991/api/v1/messaging/e2ee/keys/query"
    assert json.loads(request.data) == body
    forwarded = {name.lower(): value for name, value in request.header_items()}
    assert forwarded["authorization"].startswith("Bearer mwa_brdg_")
    assert "synthetic-browser-supplied" not in forwarded["authorization"]
    assert "cookie" not in forwarded
    assert "x-messaging-service-key" not in forwarded
    assert "x-csrftoken" not in forwarded
    verified_actor, verified_session, bound_member, _expiry = verify_browser_delegation(
        forwarded["authorization"].removeprefix("Bearer ")
    )
    assert (verified_actor.pk, verified_session.pk, bound_member) == (
        actor.pk,
        session.pk,
        member.pk,
    )
    assert b"mwa_brdg_" not in allowed.content


@pytest.mark.parametrize(
    "path",
    ["https://outside.example.test/identity", "devices/anything/revoke", "conversations"],
)
def test_unsupported_proxy_write_paths_are_never_forwarded(monkeypatch, path):
    _actor, member, _assignment, client, session = _setup()
    calls = _capture(monkeypatch)
    response = client.post(
        _proxy(member, path),
        {"body": "Must never become a plaintext write"},
        content_type="application/json",
        **_headers(session),
    )
    assert response.status_code == 404
    assert calls == []


def test_proxy_query_and_body_bounds_and_remote_origin_fail_before_forwarding(
    monkeypatch, settings
):
    _actor, member, _assignment, client, session = _setup()
    calls = _capture(monkeypatch)
    for query in (
        "?limit=1&limit=2",
        "?upstream=https://outside.example.test",
        "?cursor=" + "x" * 2049,
    ):
        assert client.get(_proxy(member) + query, **_headers(session)).status_code == 400
    assert (
        client.post(
            _proxy(member, "keys/query"),
            {"request": {"padding": "x" * (64 * 1024)}},
            content_type="application/json",
            **_headers(session),
        ).status_code
        == 413
    )
    settings.DASHBOARD_MESSAGES_RELAY_ORIGIN = "https://outside.example.test"
    assert client.get(_proxy(member), **_headers(session)).status_code == 503
    assert calls == []


@pytest.mark.parametrize("mode", ["redirect", "non_json", "oversize"])
def test_upstream_redirects_and_invalid_or_oversized_responses_are_not_exposed(monkeypatch, mode):
    _actor, member, _assignment, client, session = _setup()
    monkeypatch.setattr("staff_dashboard.messaging.MAX_RESPONSE", 256)
    reply = {
        "redirect": _Reply(status=302),
        "non_json": _Reply(
            raw=b"Protected synthetic upstream diagnostics", content_type="text/html"
        ),
        "oversize": _Reply(raw=b"x" * 257),
    }[mode]
    calls = _capture(monkeypatch, reply)
    response = client.get(_proxy(member), **_headers(session))
    assert response.status_code == 503
    assert len(calls) == 1
    assert b"Protected synthetic" not in response.content


def test_browser_delegation_is_internal_key_gated_and_member_scoped_not_a_public_api_bearer():
    actor, member, _assignment, _client, session = _setup()
    second_member = _user("member")
    CareAssignment.objects.create(staff=actor, member=second_member)
    token = issue_browser_delegation(session, member.pk)
    client = APIClient()
    headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
    url = reverse("internal_messaging_authorize")
    assert (
        client.post(url, {"operation": "staff_list"}, format="json", **headers).status_code == 403
    )
    protected = {**headers, "HTTP_X_MESSAGING_SERVICE_KEY": SERVICE_KEY}
    own = client.post(url, {"operation": "staff_list"}, format="json", **protected)
    assert own.status_code == 200
    assert own.json()["assigned_member_ids"] == [str(member.pk)]
    assert own.json()["browser_member_id"] == str(member.pk)
    denied = client.post(
        url,
        {"operation": "scope", "member_id": str(second_member.pk)},
        format="json",
        **protected,
    )
    assert denied.status_code == 403
    assert client.get(reverse("accounts:me"), **headers).status_code == 401


def test_signed_delegation_cannot_be_tampered_replayed_after_expiry_or_issued_for_api_channel():
    _actor, member, assignment, _client, session = _setup()
    issued = timezone.now().replace(microsecond=0)
    with patch("staff_dashboard.messages_delegation.timezone.now", return_value=issued):
        token = issue_browser_delegation(session, member.pk)
        assert verify_browser_delegation(token)[2] == member.pk
        changed = token[:-5] + ("A" if token[-5] != "A" else "B") + token[-4:]
        with pytest.raises(AuthenticationFailed):
            verify_browser_delegation(changed)
    with patch(
        "staff_dashboard.messages_delegation.timezone.now",
        return_value=issued + timedelta(seconds=5),
    ):
        with pytest.raises(AuthenticationFailed):
            verify_browser_delegation(token)
    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    with pytest.raises(AuthenticationFailed):
        verify_browser_delegation(issue_browser_delegation(session, member.pk))
    session.channel = AuthSession.Channel.API
    with pytest.raises(AssertionError):
        issue_browser_delegation(session, member.pk)


def test_database_failure_in_assignment_guard_is_a_generic_unavailable_response(monkeypatch):
    _actor, member, _assignment, client, session = _setup()

    def unavailable(*_args, **_kwargs):
        raise OperationalError("Protected synthetic database diagnostics")

    monkeypatch.setattr("staff_dashboard.messaging.User.objects.filter", unavailable)
    response = client.get(_bootstrap(member), **_headers(session))
    assert response.status_code == 503
    assert b"Protected synthetic" not in response.content


def test_device_access_only_current_mfa_binding_authorized_staff_and_immutable_endpoint():
    actor, member, assignment, client, session = _setup()
    url = reverse("staff_dashboard:messages_device_access", args=[member.pk])
    first = client.get(url, **_headers(session))
    assert first.status_code == 200
    share = first.json()["access_share"]
    assert len(share) == 64 and share == client.get(url, **_headers(session)).json()["access_share"]
    assert "no-store" in first["Cache-Control"]
    assert set(first.json()) == {"access_share"}
    assert client.get(url).status_code == 401
    new_browser = staff_client(actor)
    replacement = AuthSession.objects.get(pk=new_browser.session[STAFF_AUTH_SESSION_KEY])
    assert new_browser.get(url, **_headers(session)).status_code == 401
    assert new_browser.get(url, **_headers(replacement)).json()["access_share"] == share
    different = {**_headers(replacement), "HTTP_X_MOTHERWELL_DEVICE_ID": "different"}
    assert new_browser.get(url, **different).json()["access_share"] != share
    assignment.is_active = False
    assignment.save()
    assert new_browser.get(url, **_headers(replacement)).status_code == 403


def test_device_proofs_use_claimed_roster_and_only_independently_published_keys(monkeypatch):
    from accounts.models import MemberMessagingDevice
    from accounts.tests.test_messaging_attestations import DEVICE, proof

    actor, member, _assignment, client, session = _setup()
    other_staff = _user()
    other_member = _user("member")
    conv = str(uuid4())
    url = reverse("staff_dashboard:messages_member_devices", args=[member.pk])
    headers = {**_headers(session), "HTTP_X_MOTHERWELL_CONVERSATION": conv}
    mid, aid = f"@{member.pk}:motherwell.local", f"@{actor.pk}:motherwell.local"
    roster = {
        "room_id": f"!{conv}:motherwell.local",
        "generation": 9,
        "member_user_id": mid,
        "staff_user_id": aid,
        "devices": [
            {
                "user_id": mid,
                "device_id": DEVICE,
                "keys": {"curve25519:" + DEVICE: "wrong key from relay"},
            },
            {"user_id": aid, "device_id": DEVICE},
            {"user_id": mid, "device_id": "STAFF-ONLY"},
            {"user_id": aid, "device_id": "MEMBER-ONLY"},
            {"user_id": f"@{other_staff.pk}:motherwell.local", "device_id": "OTHER-STAFF"},
        ],
    }
    upstream = _capture(monkeypatch, _Reply(roster))
    assert client.get(url, HTTP_X_MOTHERWELL_CONVERSATION=conv).status_code == 401
    assert upstream == []
    missing = client.get(url, **headers)
    assert missing.status_code == 200
    assert missing.json()["devices"] == missing.json()["staff_devices"] == []
    member_proof = proof(member)
    member_proof.pop("signature")
    staff_proof = proof(actor, purpose="staff")
    staff_proof.pop("signature")
    assert member_proof["device_id"] == staff_proof["device_id"]
    assert member_proof["ed25519"] != staff_proof["ed25519"]
    MemberMessagingDevice.objects.create(member=member, **member_proof)
    MemberMessagingDevice.objects.create(member=actor, **staff_proof)
    MemberMessagingDevice.objects.create(
        member=member, **{**member_proof, "device_id": "MEMBER-ONLY"}
    )
    MemberMessagingDevice.objects.create(member=actor, **{**staff_proof, "device_id": "STAFF-ONLY"})
    MemberMessagingDevice.objects.create(
        member=actor, **{**staff_proof, "device_id": "OTHER-STAFF"}
    )
    MemberMessagingDevice.objects.create(
        member=other_member, **{**member_proof, "ed25519": "b" * 43}
    )
    MemberMessagingDevice.objects.create(
        member=other_staff, **{**staff_proof, "device_id": "OTHER-STAFF", "ed25519": "b" * 43}
    )
    res = client.get(url, **headers)
    assert res.status_code == 200
    assert res.json() == {
        "member_id": str(member.pk),
        "staff_id": str(actor.pk),
        "conversation_id": conv,
        "generation": 9,
        "devices": [member_proof],
        "staff_devices": [staff_proof],
    }
    assert upstream[-1][0].full_url.endswith("/" + conv + "/roster")
    assert {"no-store", "private"} <= {
        directive.strip() for directive in res["Cache-Control"].split(",")
    }
    for changed in (
        {"staff_user_id": None},
        {"staff_user_id": f"@{other_staff.pk}:motherwell.local"},
        {"member_user_id": aid},
        {"room_id": "!another:motherwell.local"},
    ):
        _capture(monkeypatch, _Reply({**roster, **changed}))
        assert client.get(url, **headers).status_code == 403
    _capture(
        monkeypatch,
        _Reply({**roster, "devices": [{"user_id": aid, "device_id": "invalid device"}]}),
    )
    assert client.get(url, **headers).status_code == 503


@pytest.mark.parametrize("change", ["assignment", "browser"])
def test_member_proof_fails_closed_if_scope_changes_during_lookup(monkeypatch, change):
    actor, member, assignment, client, session = _setup()
    conv = str(uuid4())
    url = reverse("staff_dashboard:messages_member_devices", args=[member.pk])

    class Relay:
        def open(self, _request, *, timeout):
            if change == "assignment":
                CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
            else:
                AuthSession.objects.filter(pk=session.pk).update(revoked_at=timezone.now())
            return _Reply(
                {
                    "room_id": f"!{conv}:motherwell.local",
                    "generation": 1,
                    "member_user_id": f"@{member.pk}:motherwell.local",
                    "staff_user_id": f"@{actor.pk}:motherwell.local",
                    "devices": [],
                }
            )

    monkeypatch.setattr("staff_dashboard.messaging.build_opener", lambda *_args: Relay())
    assert client.get(
        url, **_headers(session), HTTP_X_MOTHERWELL_CONVERSATION=conv
    ).status_code in (401, 403)


def test_care_team_record_is_readable_only_by_current_assignments_and_writes_are_idempotent(
    monkeypatch,
):
    actor, member, assignment, client, session = _setup()
    conversation, event_id = uuid4(), uuid4()
    route = reverse("staff_dashboard:messages_care_history", args=[member.pk])
    event = {
        "event_id": "$" + str(event_id),
        "sender": f"@{member.pk}:motherwell.local",
        "room_id": f"!{conversation}:motherwell.local",
        "origin_server_ts": 1000,
    }
    _capture(monkeypatch, _Reply({"results": [event]}))
    data = {
        "conversation": str(conversation),
        "entries": [{"id": event["event_id"], "body": "Synthetic chart entry"}],
    }
    for _ in range(2):
        assert (
            client.post(
                route, data, content_type="application/json", **_headers(session)
            ).status_code
            == 200
        )
    assert CareTeamTranscriptEntry.objects.count() == 1
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT body FROM messaging_careteamtranscriptentry WHERE event_id=%s", [event_id]
        )
        assert "Synthetic chart entry" not in cursor.fetchone()[0]
    other = _user()
    reader = staff_client(other)
    other_session = AuthSession.objects.get(pk=reader.session[STAFF_AUTH_SESSION_KEY])
    assert reader.get(route, **_headers(other_session)).status_code == 403
    linked = CareAssignment.objects.create(member=member, staff=other)
    response = reader.get(route, **_headers(other_session))
    assert response.json()["entries"][0]["body"] == "Synthetic chart entry"
    assert response.json()["entries"][0]["member"] is True
    assert reader.get(route, **_headers(session)).status_code == 401
    linked.is_active = False
    linked.save()
    assert reader.get(route, **_headers(other_session)).status_code == 403
    data["entries"][0]["id"] = "$" + str(uuid4())
    assert (
        client.post(route, data, content_type="application/json", **_headers(session)).status_code
        == 409
    )


def test_transcript_receipt_queries_stay_constant_for_a_full_batch(monkeypatch):
    actor, member, _assignment, client, session = _setup()
    route = reverse("staff_dashboard:messages_care_history", args=[member.pk])
    conversation = uuid4()

    def batch(count):
        ids = [f"${uuid4()}" for _ in range(count)]
        events = [
            {
                "event_id": event_id,
                "sender": f"@{member.pk}:motherwell.local",
                "room_id": f"!{conversation}:motherwell.local",
                "origin_server_ts": 1000 + index,
            }
            for index, event_id in enumerate(ids)
        ]
        _capture(monkeypatch, _Reply({"results": events}))
        return {
            "conversation": str(conversation),
            "entries": [{"id": event_id, "body": "Synthetic receipt"} for event_id in ids],
        }, ids

    for count in (1, 16):
        data, ids = batch(count)
        with CaptureQueriesContext(connection) as queries:
            response = client.post(
                route, data, content_type="application/json", **_headers(session)
            )
        assert response.status_code == 200
        assert response.json()["saved"] == [event_id[1:] for event_id in ids]
        if count == 1:
            small_count = len(queries)
        else:
            assert len(queries) == small_count
            retry = client.post(route, data, content_type="application/json", **_headers(session))
            assert retry.status_code == 200

    assert CareTeamTranscriptEntry.objects.filter(member=member).count() == 17
    assert AuditEvent.objects.filter(actor=actor, action="care_transcript.add").count() == 17


@pytest.mark.concurrency
def test_overlapping_transcript_batches_keep_all_entries_and_audit_each_once(monkeypatch):
    actor, member = _user(), _user("member")
    conversation, shared_id, first_id, second_id = (uuid4() for _ in range(4))
    pending_ready = Barrier(2, timeout=5)
    bulk_create = CareTeamTranscriptEntry.objects.bulk_create

    def synchronized_insert(pending):
        if len(pending) == 2:
            pending_ready.wait()
        return bulk_create(pending)

    monkeypatch.setattr(CareTeamTranscriptEntry.objects, "bulk_create", synchronized_insert)

    def save(unique_id):
        try:
            entries = [
                CareTeamTranscriptEntry(
                    event_id=event_id,
                    member=member,
                    conversation_id=conversation,
                    sender_id=member.pk,
                    received_by=actor,
                    sent_at=timezone.now(),
                    body="Synthetic overlapping receipt",
                )
                for event_id in sorted((shared_id, unique_id))
            ]
            with transaction.atomic():
                _store_entries(actor, member.pk, conversation, entries, {})
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(save, [first_id, second_id], timeout=15))

    expected_ids = {first_id, second_id, shared_id}
    assert set(CareTeamTranscriptEntry.objects.values_list("pk", flat=True)) == expected_ids
    assert sorted(
        AuditEvent.objects.filter(actor=actor, action="care_transcript.add").values_list(
            "target_id", flat=True
        )
    ) == sorted(str(pk) for pk in expected_ids)


def test_care_history_stores_relay_provider_without_guessing_member_event_ownership(monkeypatch):
    actor, member, _assignment, client, session = _setup()
    past_provider = _user()
    outsider = _user("member")
    route = reverse("staff_dashboard:messages_care_history", args=[member.pk])
    conversation = uuid4()
    senders = [member, past_provider, outsider]
    events = [
        {
            "event_id": f"${uuid4()}",
            "sender": f"@{sender.pk}:motherwell.local",
            "room_id": f"!{conversation}:motherwell.local",
            "origin_server_ts": 1000 + i,
        }
        for i, sender in enumerate(senders)
    ]
    data = {
        "conversation": str(conversation),
        "cursor": "prior-events",
        "entries": [{"id": event["event_id"], "body": "Saved text"} for event in events],
    }
    upstream = _capture(monkeypatch, _Reply({"results": events}))
    assert (
        client.post(route, data, content_type="application/json", **_headers(session)).status_code
        == 200
    )
    assert (
        "care_providers=1" in upstream[0][0].full_url
        and "cursor=prior-events" in upstream[0][0].full_url
    )
    assert dict(CareTeamTranscriptEntry.objects.values_list("sender_id", "care_provider_id")) == {
        member.pk: None,
        past_provider.pk: past_provider.pk,
        outsider.pk: None,
    }

    _capture(
        monkeypatch,
        _Reply(
            {
                "results": events,
                "care_providers": {events[0]["event_id"]: str(past_provider.pk)},
            }
        ),
    )
    data["entries"][0]["body"] = "Changed text"
    assert (
        client.post(route, data, content_type="application/json", **_headers(session)).status_code
        == 200
    )
    saved = CareTeamTranscriptEntry.objects.get(sender_id=member.pk)
    assert saved.care_provider_id == past_provider.pk
    assert saved.received_by_id == actor.pk and saved.body == "Saved text"
    assert CareTeamTranscriptEntry.objects.count() == 3
    _capture(
        monkeypatch,
        _Reply(
            {
                "results": events,
                "care_providers": {events[1]["event_id"]: str(actor.pk)},
            }
        ),
    )
    assert (
        client.post(route, data, content_type="application/json", **_headers(session)).status_code
        == 503
    )
    assert (
        CareTeamTranscriptEntry.objects.get(sender_id=past_provider.pk).care_provider_id
        == past_provider.pk
    )


def test_care_history_providers_and_entries_are_scoped_to_member_and_provider():
    actor, member, assignment, client, session = _setup()
    previous, earlier = _user(), _user("clinical")
    other_member = _user("member")
    User.objects.filter(pk=previous.pk).update(first_name="Previous", last_name="Provider")
    anchor = timezone.now()

    def archived(provider, sent_at, owner=member):
        return CareTeamTranscriptEntry(
            event_id=uuid4(),
            member=owner,
            conversation_id=uuid4(),
            sender_id=owner.pk,
            care_provider_id=provider,
            received_by=actor,
            sent_at=sent_at,
            body="Saved text",
        )

    other_row = archived(earlier.pk, anchor + timedelta(hours=1), other_member)
    earlier_row = archived(earlier.pk, anchor - timedelta(days=1))
    unknown_row = archived(None, anchor + timedelta(minutes=1))
    CareTeamTranscriptEntry.objects.bulk_create(
        [
            other_row,
            earlier_row,
            unknown_row,
            *(archived(previous.pk, anchor - timedelta(seconds=i)) for i in range(51)),
        ]
    )
    route = reverse("staff_dashboard:messages_care_history", args=[member.pk])
    headers = _headers(session)
    listing = client.get(route, {"view": "providers"}, **headers)
    assert listing.status_code == 200
    assert listing.json() == {
        "providers": [
            {"id": str(previous.pk), "name": "Previous Provider", "last_at": anchor.isoformat()},
            {
                "id": str(earlier.pk),
                "name": earlier.get_full_name(),
                "last_at": earlier_row.sent_at.isoformat(),
            },
        ],
        "before": None,
    }
    assert "private" in listing["Cache-Control"] and "no-store" in listing["Cache-Control"]
    legacy = client.get(route, **headers).json()
    assert legacy["entries"][0]["id"] == str(unknown_row.pk)
    response = client.get(route, {"provider": previous.pk}, **headers)
    assert response.status_code == 200
    page = response.json()
    assert len(page["entries"]) == 50 and page["before"] == page["entries"][-1]["id"]
    more = client.get(route, {"provider": previous.pk, "before": page["before"]}, **headers).json()
    assert len(more["entries"]) == 1 and more["before"] is None
    for row in (earlier_row, unknown_row, other_row):
        assert (
            client.get(route, {"provider": previous.pk, "before": row.pk}, **headers).status_code
            == 400
        )
    assignment.is_active = False
    assignment.save()
    assert client.get(route, {"view": "providers"}, **headers).status_code == 403
    assert client.get(route, {"provider": previous.pk}, **headers).status_code == 403


def test_care_history_provider_summary_paginates_within_member():
    actor, member, _assignment, client, session = _setup()
    other_member = _user("member")
    provider_ids = [uuid4() for _ in range(52)]
    anchor = timezone.now()
    CareTeamTranscriptEntry.objects.bulk_create(
        [
            CareTeamTranscriptEntry(
                event_id=uuid4(),
                member=owner,
                conversation_id=uuid4(),
                sender_id=owner.pk,
                care_provider_id=provider_id,
                received_by=actor,
                sent_at=anchor - timedelta(seconds=i),
                body="Saved text",
            )
            for i, provider_id in enumerate(provider_ids)
            for owner in [other_member if i == len(provider_ids) - 1 else member]
        ]
    )
    route = reverse("staff_dashboard:messages_care_history", args=[member.pk])
    headers = _headers(session)
    first = client.get(route, {"view": "providers"}, **headers).json()
    assert [row["id"] for row in first["providers"]] == [str(value) for value in provider_ids[:50]]
    second = client.get(route, {"view": "providers", "before": first["before"]}, **headers).json()
    assert [row["id"] for row in second["providers"]] == [str(provider_ids[50])]
    assert second["before"] is None
    assert (
        client.get(route, {"view": "providers", "before": provider_ids[-1]}, **headers).status_code
        == 400
    )


def test_browser_proof_reaches_only_assigned_member_and_rejects_swapped_keys():
    from accounts.services import _issue_session_locked
    from accounts.tests.test_messaging_attestations import proof

    actor, member, assignment, browser, session = _setup()
    headers = _headers(session)
    device = headers["HTTP_X_MOTHERWELL_DEVICE_ID"]
    endpoint = reverse("staff_dashboard:messages_device_access", args=[member.pk])
    mobile = APIClient()
    mobile.credentials(HTTP_AUTHORIZATION=f"Bearer {_issue_session_locked(member).access}")
    lookup = reverse("accounts:care-device", args=[actor.pk])

    def post(body, **extra):
        return browser.post(endpoint, body, content_type="application/json", **{**headers, **extra})

    body = proof(actor, device=device, purpose="staff")
    assert post(proof(actor, device=device)).status_code == 400
    assert post(body, HTTP_X_MOTHERWELL_BROWSER_BINDING="0" * 64).status_code == 401
    assert post(body).status_code == post(body).status_code == 200
    assert post(proof(actor, device=device, purpose="staff")).status_code == 409
    assert mobile.get(lookup).json()["devices"] == [
        {k: v for k, v in body.items() if k != "signature"}
    ]
    other = _user("member")
    mobile.credentials(HTTP_AUTHORIZATION=f"Bearer {_issue_session_locked(other).access}")
    assert mobile.get(lookup).json()["devices"] == []
    mobile.credentials(HTTP_AUTHORIZATION=f"Bearer {_issue_session_locked(member).access}")
    assignment.is_active = False
    assignment.save()
    assert mobile.get(lookup).json()["devices"] == []
    assert post(body).status_code == 403
