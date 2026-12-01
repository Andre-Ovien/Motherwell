"""Synthetic tests for the content-free Node Community policy bridge."""

import hashlib
import hmac
import json
from datetime import timedelta
from uuid import uuid4

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AuthSession
from community import services
from community.models import (
    CommunityBlock,
    CommunityComment,
    CommunityEvent,
    CommunityPost,
    CommunityProfile,
    CommunityReport,
)
from community.tests.test_community import make_user, member
from core.crypto import decrypt_json
from core.internal_community import DOMAIN, browser_binding
from staff_dashboard.common import STAFF_AUTH_SESSION_KEY
from staff_dashboard.tests.helpers import staff_client
from tests.test_internal_messaging import credential

pytestmark = pytest.mark.django_db
KEY = "synthetic-community-policy-key-isolated-tests-only"


@pytest.fixture(autouse=True)
def configure(settings):
    settings.COMMUNITY_SERVICE_SHARED_SECRET = KEY


@pytest.fixture
def moderator():
    from community.models import CommunityModerator

    actor = make_user("care")
    CommunityModerator.objects.create(user=actor)
    return actor


@pytest.fixture
def guidelines(moderator):
    return services.publish_guidelines(
        actor=moderator,
        version=1,
        title="Synthetic bridge policy",
        content="Synthetic isolated policy; never published to members.",
    )


def rpc(
    token=None,
    operation="authorize",
    payload=None,
    *,
    key=KEY,
    action=None,
    nonce=None,
    client=None,
    binding=None,
):
    client = client or APIClient()
    headers = {"HTTP_X_COMMUNITY_SERVICE_KEY": key, "HTTP_IDEMPOTENCY_KEY": action or str(uuid4())}
    if token:
        headers["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    if binding:
        headers["HTTP_X_COMMUNITY_BROWSER_BINDING"] = binding
    body = {"operation": operation, "nonce": str(nonce or uuid4()), "payload": payload or {}}
    if isinstance(client, APIClient):
        return client.post(reverse("internal_community"), body, format="json", **headers)
    return client.post(
        reverse("internal_community"), json.dumps(body), content_type="application/json", **headers
    )


def content(response):
    assert response.status_code == 200, response.content
    return response.json()["payload"]["data"]


@pytest.mark.parametrize("key", ["", "wrong-key", "é" * 40, "x" * 257])
def test_service_key_is_checked_before_account_queries(key, django_assert_num_queries):
    with django_assert_num_queries(0):
        assert rpc("mwa_unknown", key=key).status_code == 403


@pytest.mark.parametrize("configuration", ["", "short", " " * 40, "é" * 40])
def test_bad_bridge_configuration_is_unavailable(settings, configuration):
    settings.COMMUNITY_SERVICE_SHARED_SECRET = configuration
    assert rpc("mwa_unknown").status_code == 503


def test_nonce_bound_snapshot_is_signed_bounded_and_content_free(guidelines):
    actor = member(guidelines)
    token, session = credential(actor)
    nonce = uuid4()
    response = rpc(token, nonce=nonce)
    data = response.json()
    snapshot = data["payload"]
    raw = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    assert data["signature"] == hmac.new(KEY.encode(), DOMAIN + raw, hashlib.sha256).hexdigest()
    assert snapshot["nonce"] == str(nonce)
    assert snapshot["actor_id"] == str(actor.pk) and snapshot["session_id"] == str(session.pk)
    assert timezone.datetime.fromisoformat(
        snapshot["valid_until"]
    ) - timezone.datetime.fromisoformat(snapshot["checked_at"]) == timedelta(seconds=5)
    assert snapshot["data"]["can_participate"] is True
    assert snapshot["data"]["blocked_member_ids"] == []
    assert (
        actor.email not in response.content.decode()
        and "PRIVATE LEGAL NAME" not in response.content.decode()
    )
    assert token not in response.content.decode()
    assert response["Cache-Control"] == "no-store, private"
    assert (
        CommunityPost.objects.count()
        == CommunityComment.objects.count()
        == CommunityReport.objects.count()
        == 0
    )


def test_draft_member_can_participate_without_guidelines():
    actor = make_user(approved=False)
    token, _ = credential(actor)
    data = content(rpc(token))
    assert data["can_participate"] is True and data["can_configure_profile"] is True
    assert data["accepted_guidelines"] is False
    assert rpc(token, "profile.ensure").status_code == 200


@pytest.mark.parametrize(
    "operation,payload",
    [
        ("authorize", {"post_body": "Private content must not enter policy"}),
        (
            "profile.update",
            {"expected_version": 0, "display_name": "Chosen", "email": "private@example.test"},
        ),
        ("profiles.resolve", {"user_ids": [str(uuid4())] * 101}),
        ("blocks.get", {"blocked_user_id": "invalid"}),
        ("session.report_target", {"session_id": "invalid"}),
    ],
)
def test_policy_payloads_are_strict(guidelines, operation, payload):
    token, _ = credential(member(guidelines))
    assert rpc(token, operation, payload).status_code == 400


def test_profile_effect_retries_get_fresh_signed_envelopes_without_repeating_update(guidelines):
    actor = member(guidelines)
    token, _ = credential(actor)
    action = str(uuid4())
    payload = {"display_name": "Chosen circle name", "expected_version": 0}
    first = rpc(token, "profile.update", payload, action=action)
    second = rpc(token, "profile.update", payload, action=action)
    assert content(first) == content(second)
    assert first.json()["payload"]["nonce"] != second.json()["payload"]["nonce"]
    assert CommunityProfile.objects.get(user=actor).version == 1
    assert (
        rpc(
            token, "profile.update", {**payload, "display_name": "Changed"}, action=action
        ).status_code
        == 409
    )
    AuthSession.objects.filter(user=actor).update(revoked_at=timezone.now())
    assert rpc(token, "profile.update", payload, action=action).status_code == 401


def test_real_participation_opt_out_and_replay_never_restore_an_old_join_state(guidelines):
    actor = member(guidelines)
    token, _ = credential(actor)
    enrollment = actor.enrollment
    key = str(uuid4())
    leave = {
        "expected_version": 0,
        "is_joined": False,
        "reason_code": "other",
        "reason_details": "Bridge leave feedback",
    }
    result = content(rpc(token, "participation.set", leave, action=key))
    assert result["is_joined"] is False
    assert "reason_code" not in result and "reason_details" not in result
    assert content(rpc(token, "participation.set", leave, action=key)) == result
    event = CommunityEvent.objects.get(actor=actor, action="community_left")
    assert decrypt_json(event.note_ciphertext)["reason_details"] == leave["reason_details"]
    assert content(rpc(token))["can_participate"] is False
    assert content(rpc(token, "guidelines.get"))["id"] == str(guidelines.pk)
    assert (
        content(rpc(token, "participation.set", {"expected_version": 1, "is_joined": True}))[
            "version"
        ]
        == 2
    )
    assert rpc(token, "participation.set", leave, action=key).status_code == 409
    enrollment.refresh_from_db()
    assert enrollment.status == "approved"


def test_alias_resolution_obeys_either_direction_block_and_never_returns_private_identity(
    guidelines,
):
    actor, peer = member(guidelines), member(guidelines)
    services.update_profile(actor=peer, expected_version=0, display_name="Peer alias")
    token, _ = credential(actor)
    payload = {"user_ids": [str(peer.pk)]}
    first = content(rpc(token, "profiles.resolve", payload))
    assert first == {"results": [{"user_id": str(peer.pk), "display_name": "Peer alias"}]}
    CommunityBlock.objects.create(blocker=peer, blocked=actor)
    assert content(rpc(token, "profiles.resolve", payload))["results"] == []
    assert content(rpc(token))["blocked_member_ids"] == [str(peer.pk)]


def test_block_reads_include_only_public_community_names_for_the_block_owner(guidelines):
    actor, named, unnamed = member(guidelines), member(guidelines), member(guidelines)
    CommunityProfile.objects.create(
        user=unnamed, display_name=CommunityProfile.default_display_name(unnamed.pk)
    )
    CommunityBlock.objects.create(blocker=actor, blocked=named)
    CommunityBlock.objects.create(blocker=actor, blocked=unnamed)
    services.update_profile(actor=named, expected_version=0, display_name="Garden friend")
    token, _ = credential(actor)
    response = rpc(token, "blocks.list")
    rows = {entry["blocked_id"]: entry for entry in content(response)["results"]}
    assert rows[str(named.pk)]["blocked_display_name"] == "Garden friend"
    assert rows[str(unnamed.pk)]["blocked_display_name"] is None
    assert named.email not in response.content.decode()
    assert named.first_name not in response.content.decode()

    detail = content(rpc(token, "blocks.get", {"blocked_user_id": str(named.pk)}))
    assert detail["blocked_display_name"] == "Garden friend"
    peer_token, _ = credential(named)
    assert content(rpc(peer_token, "blocks.list"))["results"] == []
    assert rpc(peer_token, "blocks.get", {"blocked_user_id": str(actor.pk)}).status_code == 404


def test_authorization_overflow_fails_closed(guidelines, monkeypatch):
    token, _ = credential(member(guidelines))
    monkeypatch.setattr(
        "core.internal_community.blocked_member_ids",
        lambda actor: [{"other_id": uuid4()} for _ in range(1001)],
    )
    assert rpc(token).status_code == 503


def test_session_reporting_requires_actual_history(guidelines):
    token, _ = credential(member(guidelines))
    assert rpc(token, "session.report_target", {"session_id": str(uuid4())}).status_code == 404


def test_only_current_moderator_can_restrict_without_sending_private_note(guidelines, moderator):
    actor = member(guidelines)
    token, _ = credential(moderator)
    body = {
        "member_id": str(actor.pk),
        "expected_version": 0,
        "is_suspended": True,
        "event_id": str(uuid4()),
    }
    original_key = str(uuid4())
    assert (
        content(rpc(token, "members.restrict", body, action=original_key))["is_suspended"] is True
    )
    member_token, _ = credential(actor)
    assert content(rpc(member_token))["can_participate"] is False
    restored = {**body, "expected_version": 1, "is_suspended": False, "event_id": str(uuid4())}
    assert content(rpc(token, "members.restrict", restored))["version"] == 2
    assert rpc(token, "members.restrict", body, action=original_key).status_code == 409
    assert (
        rpc(token, "members.restrict", {**body, "note": "Private moderator content"}).status_code
        == 400
    )
    moderator.community_moderator.is_active = False
    moderator.community_moderator.version += 1
    moderator.community_moderator.save(update_fields=["is_active", "version"])
    assert rpc(token, "members.restriction", {"member_id": str(actor.pk)}).status_code == 403


def test_browser_requires_current_mfa_and_original_session_binding(moderator):
    client = staff_client(moderator)
    session = AuthSession.objects.get(pk=client.session[STAFF_AUTH_SESSION_KEY])
    response = rpc(client=client)
    assert content(response)["is_moderator"] is True
    assert response.json()["payload"]["browser_binding"] == browser_binding(session)
    assert rpc(operation="guidelines.get", client=client).status_code == 401
    other_client = staff_client(moderator)
    assert rpc(client=other_client, binding=browser_binding(session)).status_code == 401
    AuthSession.objects.filter(pk=session.pk).update(revoked_at=timezone.now())
    assert rpc(client=client, binding=browser_binding(session)).status_code == 401


def test_slow_snapshot_rolls_back_a_policy_write(guidelines, monkeypatch):
    actor = member(guidelines)
    token, _ = credential(actor)
    from core.internal_community import execute_policy

    def delayed(request, operation, payload):
        data = execute_policy(request, operation, payload)
        request.community_checked_at -= timedelta(seconds=6)
        return data

    monkeypatch.setattr("core.internal_community.execute_policy", delayed)
    assert rpc(token, "profile.ensure").status_code == 503
    assert not CommunityProfile.objects.filter(user=actor).exists()


def test_legacy_public_api_is_closed_while_internal_policy_and_spaces_remain_distinct(settings):
    settings.COMMUNITY_ALLOW_LEGACY_CONTENT_API = False
    client = APIClient()
    for path in ["posts/", "profile/", "reports/", "guidelines/", "participation/"]:
        response = client.get(f"/api/v1/community/{path}")
        assert response.status_code == 410
    assert client.get("/api/v1/community/sessions/").status_code == 401
    token, _ = credential(make_user(approved=False))
    assert rpc(token).status_code == 200
    assert (
        CommunityPost.objects.count()
        == CommunityComment.objects.count()
        == CommunityReport.objects.count()
        == 0
    )


def test_legacy_staff_post_actions_redirect_or_stop_without_processing_content(settings, moderator):
    settings.COMMUNITY_ALLOW_LEGACY_CONTENT_API = False
    settings.COMMUNITY_STAFF_ORIGIN = "http://127.0.0.1:8020"
    settings.LOCAL_DEVELOPMENT = True
    client = staff_client(moderator)
    response = client.get(reverse("staff_dashboard:moderation_posts"))
    assert response.status_code == 302 and response.url == "http://127.0.0.1:8020/staff/"
    assert (
        client.post(
            reverse("staff_dashboard:moderation_posts"), {"body": "Must not become a post"}
        ).status_code
        == 409
    )
    assert not CommunityPost.objects.exists()
