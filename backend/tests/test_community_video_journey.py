import base64
import hashlib
import json
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.db import connection
from django.utils import timezone
from livekit import api
from rest_framework.test import APIClient

from care_continuity import replays
from community.models import CommunityModerator
from community.services import publish_guidelines
from community_sessions.models import CommunitySession, SessionRegistration
from enrollment.models import Enrollment, EnrollmentQuestionnaire
from tests.test_care_journey import authenticated_actor
from video import operations, provider
from video.models import VideoAdmission, VideoOperation, VideoRoom

pytestmark = pytest.mark.django_db(transaction=True)


class ProviderDouble:
    def __init__(self):
        self.fail_removal = False

    def provision(self, name, capacity):
        # Scheduled rooms reserve places for the host and the recorder.
        assert not connection.in_atomic_block and capacity == 4
        return {"sid": "RM_synthetic_journey"}

    def enable(self, name, identity, *, media_mode, is_speaker):
        assert not connection.in_atomic_block
        return {
            "sid": VideoAdmission.objects.get(identity=identity).participant_sid,
            "permission": provider.media_permissions(media_mode, is_speaker),
        }

    def revoke(self, name, identity, cutoff):
        assert not connection.in_atomic_block
        if self.fail_removal:
            raise provider.ProviderError("synthetic_provider_outage")
        return {}

    def delete(self, name):
        assert not connection.in_atomic_block
        return {}


def post(client, path, body=None, *, key=None):
    return client.post(path, body or {}, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid4()))


def joined_webhook(settings, room, admission):
    raw = json.dumps(
        {
            "id": str(uuid4()),
            "event": "participant_joined",
            "createdAt": str(int(timezone.now().timestamp())),
            "room": {"name": room.room_name, "sid": room.provider_sid},
            "participant": {"identity": admission.identity, "sid": f"PA_{admission.pk.hex}"},
        },
        separators=(",", ":"),
    ).encode()
    digest = base64.b64encode(hashlib.sha256(raw).digest()).decode()
    signature = (
        api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_sha256(digest)
        .with_ttl(timedelta(seconds=60))
        .to_jwt()
    )
    response = APIClient().post(
        "/api/v1/video/webhooks/livekit/",
        raw,
        content_type="application/webhook+json",
        HTTP_AUTHORIZATION=signature,
    )
    assert response.status_code == 200, response.data


def test_authenticated_community_schedule_video_block_and_moderation_journey(settings, monkeypatch):
    settings.VIDEO_ENABLED = True
    settings.LIVEKIT_URL = "wss://synthetic.livekit.cloud"
    settings.LIVEKIT_API_KEY = "synthetic-api-key"
    settings.LIVEKIT_API_SECRET = "synthetic-test-secret-that-is-not-a-real-provider-secret"
    adapter = ProviderDouble()
    monkeypatch.setattr(provider, "get_provider", lambda: adapter)
    host, host_api = authenticated_actor("group-host@example.test", "care")
    first, first_api = authenticated_actor("group-first@example.test", "member")
    second, second_api = authenticated_actor("group-second@example.test", "member")
    CommunityModerator.objects.create(user=host)
    rules = publish_guidelines(
        actor=host,
        version=1,
        title="Synthetic guidelines",
        content="Synthetic policy fixture only.",
    )
    form = EnrollmentQuestionnaire.objects.create(
        version=1,
        title="Synthetic",
        questions=[{"key": "test", "label": "Synthetic", "type": "boolean"}],
    )
    for actor, client, alias in (
        (first, first_api, "Synthetic Mira"),
        (second, second_api, "Synthetic Ava"),
    ):
        Enrollment.objects.create(
            member=actor,
            questionnaire=form,
            status="approved",
            submitted_at=timezone.now(),
            approved_at=timezone.now(),
        )
        response = post(
            client,
            "/api/v1/community/guidelines/accept/",
            {"guidelines_id": str(rules.pk), "accepted": True},
        )
        assert response.status_code in {200, 201}, response.data
        response = client.patch(
            "/api/v1/community/profile/",
            {"expected_version": 0, "display_name": alias},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        assert response.status_code in {200, 201}, response.data
    peer_post = post(
        second_api,
        "/api/v1/community/posts/",
        {"submission_id": str(uuid4()), "body": "Synthetic peer post"},
    )
    assert peer_post.status_code == 201
    start = timezone.now() + timedelta(seconds=30)
    created = post(
        host_api,
        "/api/v1/community/sessions/staff/",
        {
            "submission_id": str(uuid4()),
            "title": "Synthetic group session",
            "media_mode": "video",
            "description": "Synthetic session details",
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=1)).isoformat(),
            "display_timezone": "America/New_York",
            "max_members": 2,
            "host_ids": [str(host.pk)],
        },
    )
    assert created.status_code == 201, created.data
    session_id = created.data["id"]
    scheduled = post(
        host_api,
        f"/api/v1/community/sessions/staff/{session_id}/actions/",
        {"action": "schedule", "expected_version": 1},
    )
    assert scheduled.status_code == 200, scheduled.data
    for client in (first_api, second_api):
        response = post(
            client,
            f"/api/v1/community/sessions/{session_id}/registration/",
            {"action": "register", "expected_version": 0},
        )
        assert response.status_code in {200, 201}, response.data
    assert post(host_api, f"/api/v1/video/sessions/{session_id}/provision/").status_code == 202
    operations.process_batch()
    room = VideoRoom.objects.get(session_id=session_id)
    assert room.status == "ready"

    with patch("django.utils.timezone.now", return_value=start + timedelta(seconds=1)):
        started = post(
            host_api,
            f"/api/v1/community/sessions/staff/{session_id}/actions/",
            {"action": "start", "expected_version": 2},
        )
        assert started.status_code == 200, started.data
        replay = replays.claim_start(CommunitySession.objects.get(pk=session_id))
        assert replay is not None
        replays.observe(
            session_id,
            api.EgressInfo(
                egress_id="EG_synthetic_journey",
                room_name=replay.room,
                status=api.EGRESS_ACTIVE,
                room_composite=replays.capture_request(replay, None),
            ),
            stored_size=None,
        )

        def enter(client):
            requested = post(client, f"/api/v1/video/sessions/{session_id}/admissions/")
            assert requested.status_code == 201, requested.data
            admission = VideoAdmission.objects.get(pk=requested.data["id"])
            credentials = post(client, f"/api/v1/video/admissions/{admission.pk}/credentials/")
            assert credentials.status_code == 200 and credentials.data["media_enabled"] is False
            joined_webhook(settings, room, admission)
            admission.refresh_from_db()
            admitted = post(
                host_api,
                f"/api/v1/video/admissions/{admission.pk}/actions/",
                {"action": "admit", "expected_version": admission.version},
            )
            assert admitted.status_code == 202, admitted.data
            operations.process_batch()
            admission.refresh_from_db()
            assert admission.status == "admitted"
            return admission

        enter(host_api)
        first_access, second_access = enter(first_api), enter(second_api)
        roster = first_api.get(f"/api/v1/video/sessions/{session_id}/participants/")
        assert roster.status_code == 200 and "email" not in str(roster.data)
        blocked = post(
            first_api,
            "/api/v1/community/blocks/",
            {"blocked_id": str(second.pk), "is_active": True, "expected_version": 0},
        )
        assert (
            blocked.status_code in {200, 201, 202}
            and blocked.data["video_enforcement_pending"] is True
        )
        first_access.refresh_from_db()
        second_access.refresh_from_db()
        assert first_access.status == "revoke_pending" and second_access.status == "admitted"
        operations.process_batch()
        first_access.refresh_from_db()
        assert first_access.status == "revoked"
        assert (
            post(first_api, f"/api/v1/video/sessions/{session_id}/admissions/").status_code == 409
        )
        assert first_api.get(f"/api/v1/community/posts/{peer_post.data['id']}/").status_code == 404
        report = post(
            first_api,
            "/api/v1/community/reports/",
            {
                "submission_id": str(uuid4()),
                "target_type": "post",
                "target_id": peer_post.data["id"],
                "reason_code": "safety",
                "statement": "Synthetic member report",
            },
        )
        assert report.status_code == 201 and "snapshot" not in report.data
        moderation = post(
            host_api,
            f"/api/v1/community/moderation/content/post/{peer_post.data['id']}/",
            {"action": "remove", "expected_version": 1, "note": "Private moderation evidence"},
        )
        assert moderation.status_code == 200
        assert second_api.get(f"/api/v1/community/posts/{peer_post.data['id']}/").status_code == 404
        suspended = post(
            host_api,
            f"/api/v1/community/moderation/members/{second.pk}/",
            {"is_suspended": True, "expected_version": 0, "note": "Private suspension evidence"},
        )
        assert (
            suspended.status_code in {200, 202}
            and suspended.data["video_enforcement_pending"] is True
        )
        adapter.fail_removal = True
        operations.process_batch()
        second_access.refresh_from_db()
        assert second_access.status == "revoke_pending" and second_access.revoked_at is None
        assert (
            post(
                second_api, f"/api/v1/video/admissions/{second_access.pk}/credentials/"
            ).status_code
            == 403
        )
        assert second_api.get("/api/v1/auth/me/").status_code == 200
        assert (
            post(
                second_api,
                "/api/v1/messaging/conversations/",
                {"category": "general", "body": "Care communication remains available"},
            ).status_code
            == 201
        )
        adapter.fail_removal = False
        VideoOperation.objects.filter(status="pending").update(available_at=timezone.now())
        operations.process_batch()
        second_access.refresh_from_db()
        assert second_access.status == "revoked"
        assert (
            SessionRegistration.objects.get(session_id=session_id, member=second).status
            == "registered"
        )
