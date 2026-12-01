import base64
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import jwt
import pytest
from django.db import DatabaseError, connection, connections, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from livekit import api as livekit_api
from rest_framework.test import APIClient

from accounts.models import User
from community import policy
from community.models import (
    CommunityBlock,
    CommunityModerator,
    CommunityRestriction,
    GuidelineAcceptance,
)
from community.services import publish_guidelines
from community_sessions.models import CommunitySession, SessionHost, SessionRegistration
from core.crypto import decrypt_json, encrypt_json, fingerprint_json
from core.models import IdempotencyRecord
from enrollment.models import Enrollment, EnrollmentQuestionnaire
from video import operations, provider, services
from video.models import VideoAdmission, VideoOperation, VideoRoom, VideoWebhookEvent

pytestmark = pytest.mark.django_db(transaction=True)


class FakeProvider:
    def __init__(self):
        self.calls = []
        self.fail = set()

    def _call(self, action, *args):
        assert not connection.in_atomic_block, "Network IO must not hold a database transaction."
        self.calls.append((action, *args))
        if action in self.fail:
            raise provider.ProviderError("synthetic_failure")

    def provision(self, name, capacity):
        self._call("provision", name, capacity)
        return {"sid": f"RM_{name[3:]}"}

    def enable(self, name, identity, *, media_mode, is_speaker):
        self._call("enable", name, identity)
        return {
            "sid": VideoAdmission.objects.get(identity=identity).participant_sid,
            "permission": provider.media_permissions(media_mode, is_speaker),
        }

    def revoke(self, name, identity, cutoff):
        self._call("revoke", name, identity, cutoff)
        return {}

    def delete(self, name):
        self._call("delete", name)
        return {}


@pytest.fixture(autouse=True)
def video_settings(settings):
    settings.VIDEO_ENABLED = True
    settings.LIVEKIT_URL = "wss://synthetic.livekit.cloud"
    settings.LIVEKIT_API_KEY = "synthetic-api-key"
    settings.LIVEKIT_API_SECRET = "synthetic-test-secret-that-is-not-a-real-provider-secret"
    settings.VIDEO_TOKEN_TTL_SECONDS = 120


@pytest.fixture
def fake(monkeypatch):
    adapter = FakeProvider()
    monkeypatch.setattr(provider, "get_provider", lambda: adapter)
    return adapter


def user(role="member"):
    return User.objects.create_user(
        email=f"{uuid4().hex}@example.test",
        password="Synthetic-video-password-384!",
        role=role,
        email_verified_at=timezone.now(),
        first_name="PRIVATE LEGAL NAME",
    )


@pytest.fixture
def host():
    actor = user("care")
    CommunityModerator.objects.create(user=actor)
    return actor


@pytest.fixture
def make_member(host):
    guidelines = publish_guidelines(
        actor=host, version=1, title="Synthetic guidelines", content="Synthetic fixture only."
    )
    questionnaire = EnrollmentQuestionnaire.objects.create(
        version=1,
        title="Synthetic",
        questions=[{"key": "test", "label": "Synthetic", "type": "boolean"}],
    )

    def create():
        actor = user()
        Enrollment.objects.create(
            member=actor,
            questionnaire=questionnaire,
            status="approved",
            submitted_at=timezone.now(),
            approved_at=timezone.now(),
        )
        GuidelineAcceptance.objects.create(
            member=actor,
            guidelines=guidelines,
            content_sha256=guidelines.content_sha256,
            accepted_at=timezone.now(),
        )
        return actor

    return create


@pytest.fixture
def session(host):
    now = timezone.now()
    row = CommunitySession.objects.create(
        creator=host,
        submission_id=uuid4(),
        payload_digest=fingerprint_json({}),
        title="Synthetic video session",
        media_mode="video",
        description_ciphertext=encrypt_json({"description": "Synthetic"}),
        starts_at=now - timedelta(minutes=1),
        ends_at=now + timedelta(hours=1),
        display_timezone="America/New_York",
        max_members=2,
        status="live",
    )
    SessionHost.objects.create(session=row, user=host, role="host")
    return row


def client(actor):
    value = APIClient()
    value.force_authenticate(actor)
    return value


def write(actor, path, body=None, key=None):
    return client(actor).post(
        path, body or {}, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid4())
    )


def ready_room(host, session, fake):
    room = services.provision_room(actor=host, session_id=session.pk)
    assert operations.process_batch() == 1
    room.refresh_from_db()
    assert room.status == "ready"
    return room


def member_admission(actor, session):
    SessionRegistration.objects.get_or_create(session=session, member=actor)
    return services.request_admission(actor=actor, session_id=session.pk)[0]


def webhook_body(room, admission=None, event="participant_joined", event_id=None, sid=None):
    value = {
        "id": event_id or str(uuid4()),
        "event": event,
        "createdAt": str(int(timezone.now().timestamp())),
        "room": {"name": room.room_name, "sid": room.provider_sid},
    }
    if admission is not None:
        value["participant"] = {
            "identity": admission.identity,
            "sid": sid or f"PA_{admission.pk.hex}",
        }
    return json.dumps(value, separators=(",", ":")).encode()


def signed_webhook(settings, raw, *, secret=None, hash_raw=None):
    digest = base64.b64encode(hashlib.sha256(hash_raw or raw).digest()).decode()
    return (
        livekit_api.AccessToken(settings.LIVEKIT_API_KEY, secret or settings.LIVEKIT_API_SECRET)
        .with_sha256(digest)
        .with_ttl(timedelta(seconds=60))
        .to_jwt()
    )


def send_webhook(settings, raw, **kwargs):
    return APIClient().post(
        "/api/v1/video/webhooks/livekit/",
        raw,
        content_type="application/webhook+json",
        HTTP_AUTHORIZATION=signed_webhook(settings, raw, **kwargs),
    )


def connect(settings, actor, room, admission):
    services.issue_credentials(actor=actor, admission_id=admission.pk)
    response = send_webhook(settings, webhook_body(room, admission))
    assert response.status_code == 200, response.data
    admission.refresh_from_db()
    return admission


def test_disabled_or_missing_provider_fails_closed_without_room_creation(settings, host, session):
    settings.VIDEO_ENABLED = False
    response = write(host, f"/api/v1/video/sessions/{session.pk}/provision/")
    assert response.status_code == 503
    assert not VideoRoom.objects.exists()
    settings.VIDEO_ENABLED = True
    settings.LIVEKIT_API_SECRET = ""
    assert write(host, f"/api/v1/video/sessions/{session.pk}/provision/").status_code == 503


def test_provisioning_uses_bounded_capacity_and_requires_provider_ack(host, session, fake):
    fake.fail.add("provision")
    room = services.provision_room(actor=host, session_id=session.pk)
    operations.process_batch()
    room.refresh_from_db()
    assert room.status == "pending"
    assert fake.calls[0][2] == session.max_members + 1
    fake.fail.clear()
    VideoOperation.objects.update(available_at=timezone.now())
    operations.process_batch()
    room.refresh_from_db()
    assert room.status == "ready" and room.provider_sid


def test_credentials_are_waiting_only_private_and_replay_bound(
    settings, host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    path = f"/api/v1/video/admissions/{admission.pk}/credentials/"
    key = str(uuid4())
    first = write(member, path, key=key)
    second = write(member, path, key=key)
    assert first.status_code == second.status_code == 200
    assert first.data == second.data
    token = jwt.decode(
        first.data["token"],
        settings.LIVEKIT_API_SECRET,
        issuer=settings.LIVEKIT_API_KEY,
        algorithms=["HS256"],
    )
    assert token["sub"] == admission.identity and token["video"]["room"] == room.room_name
    assert token["exp"] - token["nbf"] <= 120
    for grant in (
        "canPublish",
        "canSubscribe",
        "canPublishData",
        "roomAdmin",
        "roomCreate",
        "roomRecord",
        "ingressAdmin",
    ):
        assert token["video"][grant] is False
    assert member.email not in str(token) and "PRIVATE LEGAL NAME" not in str(token)
    assert write(member, path).status_code == 200
    assert write(member, path, key=key).status_code == 409
    record = IdempotencyRecord.objects.filter(operation="video.credentials.issue").first()
    assert first.data["token"] not in record.response_ciphertext


def test_near_end_expired_credential_snapshot_never_replays(host, session, fake, make_member):
    ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    path = f"/api/v1/video/admissions/{admission.pk}/credentials/"
    key = str(uuid4())
    assert write(member, path, key=key).status_code == 200
    record = IdempotencyRecord.objects.get(operation="video.credentials.issue")
    data = decrypt_json(record.response_ciphertext)
    data["expires_at"] = (timezone.now() - timedelta(seconds=1)).isoformat()
    record.response_ciphertext = encrypt_json(data)
    record.save(update_fields=["response_ciphertext"])
    assert write(member, path, key=key).status_code == 409


def test_group_video_accepts_verified_member_without_enrollment(host, session, fake, make_member):
    member = make_member()
    Enrollment.objects.filter(member=member).delete()
    ready_room(host, session, fake)
    response = client(member).get(
        "/api/v1/community/sessions/", {"media_mode": "video", "scope": "upcoming"}
    )
    assert response.status_code == 200
    assert any(item["id"] == str(session.pk) for item in response.json()["results"])
    registered = write(
        member,
        f"/api/v1/community/sessions/{session.pk}/registration/",
        {"action": "register", "expected_version": 0},
    )
    assert registered.status_code == 200
    admission = write(member, f"/api/v1/video/sessions/{session.pk}/admissions/")
    assert admission.status_code in (200, 201) and admission.json()["status"] == "waiting"


def test_unregistered_or_suspended_members_cannot_reserve(host, session, fake, make_member):
    ready_room(host, session, fake)
    member = make_member()
    route = f"/api/v1/video/sessions/{session.pk}/admissions/"
    assert write(member, route).status_code == 403
    SessionRegistration.objects.create(session=session, member=member)
    CommunityRestriction.objects.create(user=member, is_suspended=True)
    assert write(member, route).status_code == 403
    assert not VideoAdmission.objects.exists()


def test_member_cannot_join_outside_live_window(host, session, fake, make_member, monkeypatch):
    ready_room(host, session, fake)
    member = make_member()
    SessionRegistration.objects.create(session=session, member=member)
    monkeypatch.setattr(
        "video.services.timezone.now", lambda: session.ends_at + timedelta(seconds=1)
    )
    assert write(member, f"/api/v1/video/sessions/{session.pk}/admissions/").status_code == 409


def test_host_admission_requires_signed_connection_and_provider_confirmation(
    settings, host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    assert (
        write(
            host,
            f"/api/v1/video/admissions/{admission.pk}/actions/",
            {"action": "admit", "expected_version": 1},
        ).status_code
        == 409
    )
    admission = connect(settings, member, room, admission)
    response = write(
        host,
        f"/api/v1/video/admissions/{admission.pk}/actions/",
        {"action": "admit", "expected_version": admission.version},
    )
    assert response.status_code == 202, response.data
    admission.refresh_from_db()
    assert admission.status == "admit_pending"
    fake.fail.add("enable")
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "admit_pending"
    fake.fail.clear()
    VideoOperation.objects.filter(action="enable").update(available_at=timezone.now())
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "admitted"
    assert admission.admitted_at is not None


@pytest.mark.parametrize("variant", ["bad_signature", "wrong_hash", "missing_exp", "future_nbf"])
def test_forged_or_malformed_webhook_cannot_authorize(
    settings, host, session, fake, make_member, variant
):
    room = ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    services.issue_credentials(actor=member, admission_id=admission.pk)
    raw = webhook_body(room, admission)
    if variant == "bad_signature":
        token = signed_webhook(
            settings, raw, secret="another-secret-that-is-long-enough-1234567890"
        )
    elif variant == "wrong_hash":
        token = signed_webhook(settings, raw, hash_raw=b"different")
    else:
        now = int(timezone.now().timestamp())
        claims = {
            "iss": settings.LIVEKIT_API_KEY,
            "nbf": now,
            "exp": now + 60,
            "sha256": base64.b64encode(hashlib.sha256(raw).digest()).decode(),
        }
        if variant == "missing_exp":
            claims.pop("exp")
        else:
            claims["nbf"] = now + 500
        token = jwt.encode(claims, settings.LIVEKIT_API_SECRET, algorithm="HS256")
    response = APIClient().post(
        "/api/v1/video/webhooks/livekit/",
        raw,
        content_type="application/webhook+json",
        HTTP_AUTHORIZATION=token,
    )
    assert response.status_code == 401
    admission.refresh_from_db()
    assert not admission.participant_sid
    assert not VideoWebhookEvent.objects.exists()


def test_room_started_can_arrive_before_the_provision_response(settings, host, session, fake):
    room = services.provision_room(actor=host, session_id=session.pk)
    sid = f"RM_{room.room_name[3:]}"

    def started(event_sid):
        return json.dumps(
            {
                "id": str(uuid4()),
                "event": "room_started",
                "createdAt": int(timezone.now().timestamp()),
                "room": {"name": room.room_name, "sid": event_sid},
            }
        ).encode()

    assert send_webhook(settings, started(sid)).status_code == 200
    room.refresh_from_db()
    assert room.status == VideoRoom.Status.PENDING
    assert room.provider_sid == ""
    assert not room.operations.filter(action="delete").exists()

    operations.process_batch()
    room.refresh_from_db()
    assert room.status == VideoRoom.Status.READY
    assert room.provider_sid == sid

    assert send_webhook(settings, started("RM_wrong")).status_code == 200
    room.refresh_from_db()
    assert room.status == VideoRoom.Status.CLOSING
    assert room.operations.filter(action="delete").exists()


def test_webhook_replays_are_deduplicated_and_changed_payload_rejected(
    settings, host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    services.issue_credentials(actor=member, admission_id=admission.pk)
    raw = webhook_body(room, admission)
    assert send_webhook(settings, raw).status_code == 200
    admission.refresh_from_db()
    version = admission.version
    assert send_webhook(settings, raw).status_code == 200
    admission.refresh_from_db()
    assert admission.version == version and VideoWebhookEvent.objects.count() == 1
    changed = json.loads(raw)
    changed["participant"]["sid"] = "PA_changed"
    assert send_webhook(settings, json.dumps(changed).encode()).status_code == 409


def test_block_revokes_requester_only_and_keeps_reservation_until_ack(
    host, session, fake, make_member
):
    ready_room(host, session, fake)
    first, second = make_member(), make_member()
    one, two = member_admission(first, session), member_admission(second, session)
    with transaction.atomic(), policy.policy_lock():
        CommunityBlock.objects.create(blocker=first, blocked=second)
        assert services.invalidate_block_pair(first.pk, second.pk) == 1
        assert services.invalidate_block_pair(first.pk, second.pk) == 1
    one.refresh_from_db()
    two.refresh_from_db()
    assert one.status == "revoke_pending" and two.status == "waiting"
    assert one.version == 2
    operations.repair_pending_revocations()
    assert VideoOperation.objects.filter(action="revoke").count() == 1
    fake.fail.add("revoke")
    operations.process_batch()
    one.refresh_from_db()
    assert one.status == "revoke_pending"
    assert write(second, f"/api/v1/video/admissions/{two.pk}/credentials/").status_code == 409
    fake.fail.clear()
    VideoOperation.objects.filter(action="revoke").update(available_at=timezone.now())
    operations.process_batch()
    one.refresh_from_db()
    assert one.status == "revoked"
    assert fake.calls[-1][0] == "revoke" and fake.calls[-1][3] >= int(timezone.now().timestamp())


def test_disabled_feature_still_reconciles_and_revokes_with_control_credentials(
    settings, host, session, fake, make_member
):
    ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    settings.VIDEO_ENABLED = False
    operations.reconcile_eligibility()
    admission.refresh_from_db()
    assert admission.status == "revoke_pending"
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"
    assert fake.calls[-1][0] == "revoke"


def test_late_enable_ack_cannot_revive_invalidated_admission(
    settings, host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    member = make_member()
    admission = connect(settings, member, room, member_admission(member, session))
    services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="admit"
    )
    operation = operations.claim_operation()
    assert operation.action == "enable"
    result = operations.execute(operation)
    with transaction.atomic(), policy.policy_lock():
        services.invalidate_participant(session.pk, member.pk, "suspended")
    operations.finish(operation, result=result)
    admission.refresh_from_db()
    assert admission.status == "revoke_pending"
    assert admission.admitted_at is None
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"


def test_host_removal_is_persistent_and_revocation_webhooks_cannot_reopen(
    settings, host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    member = make_member()
    admission = connect(settings, member, room, member_admission(member, session))
    response = write(
        host,
        f"/api/v1/video/admissions/{admission.pk}/actions/",
        {"action": "remove", "expected_version": admission.version},
    )
    assert response.status_code == 202, response.data
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"
    assert SessionRegistration.objects.get(session=session, member=member).status == "removed"
    confirmed_at = admission.revoked_at
    raw = webhook_body(room, admission)
    assert send_webhook(settings, raw).status_code == 200
    admission.refresh_from_db()
    assert admission.status == "revoke_pending"
    assert write(member, f"/api/v1/video/admissions/{admission.pk}/credentials/").status_code in {
        403,
        409,
    }
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"
    assert admission.revoked_at == confirmed_at
    assert send_webhook(settings, raw).status_code == 200
    admission.refresh_from_db()
    assert admission.status == "revoked"
    assert write(member, f"/api/v1/video/sessions/{session.pk}/admissions/").status_code == 403


def test_expired_or_stale_worker_lease_cannot_ack_new_claim(host, session, fake):
    services.provision_room(actor=host, session_id=session.pk)
    old = operations.claim_operation()
    VideoRoom.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
    fresh = operations.claim_operation()
    assert old.lease_id != fresh.lease_id
    assert operations.finish(old, result={"sid": "RM_stale"}) is False
    assert operations.finish(fresh, result={"sid": "RM_fresh"}) is True


def test_room_cancellation_retains_pending_until_all_provider_revocations(
    host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    with transaction.atomic(), policy.policy_lock():
        services.invalidate_session(session.pk, "session_cancelled")
    operations.process_batch()
    room.refresh_from_db()
    admission.refresh_from_db()
    assert room.status == "closed" and admission.status == "revoked"
    assert [call[0] for call in fake.calls][-2:] == ["revoke", "delete"]


def test_reservation_capacity_and_block_separation_are_race_safe(host, session, fake, make_member):
    ready_room(host, session, fake)
    first, second = make_member(), make_member()
    for member in (first, second):
        SessionRegistration.objects.create(session=session, member=member)
    CommunityBlock.objects.create(blocker=first, blocked=second)
    barrier = Barrier(2)

    def reserve(actor_id):
        try:
            actor = User.objects.get(pk=actor_id)
            barrier.wait(timeout=5)
            response = write(actor, f"/api/v1/video/sessions/{session.pk}/admissions/")
            return response.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(reserve, [first.pk, second.pk]))
    assert sorted(responses) == [201, 409]
    assert VideoAdmission.objects.count() == 1


def test_cross_user_admission_is_hidden_and_member_cannot_moderate(
    host, session, fake, make_member
):
    ready_room(host, session, fake)
    first, second = make_member(), make_member()
    admission = member_admission(first, session)
    assert client(second).get(f"/api/v1/video/admissions/{admission.pk}/").status_code == 404
    assert write(second, f"/api/v1/video/admissions/{admission.pk}/credentials/").status_code == 404
    assert (
        write(
            first,
            f"/api/v1/video/admissions/{admission.pk}/actions/",
            {"action": "admit", "expected_version": admission.version},
        ).status_code
        == 403
    )


def test_video_identity_and_revoked_state_are_immutable_in_database(
    host, session, fake, make_member
):
    ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    with pytest.raises(DatabaseError), transaction.atomic():
        VideoAdmission.objects.filter(pk=admission.pk).update(identity="ad_rewritten")
    services.leave_admission(actor=member, admission_id=admission.pk)
    operations.process_batch()
    with pytest.raises(DatabaseError), transaction.atomic():
        VideoAdmission.objects.filter(pk=admission.pk).update(status="waiting", version=4)


def test_roster_queries_are_bounded_and_never_include_legal_names(host, session, fake, make_member):
    ready_room(host, session, fake)
    for _ in range(12):
        actor = make_member()
        VideoAdmission.objects.create(
            session=session,
            user=actor,
            room_name=session.video_room.room_name,
            identity=f"ad_{uuid4().hex}",
            status="revoked",
            revoked_at=timezone.now(),
        )
    host_client = client(host)
    with CaptureQueriesContext(connection) as small:
        response = host_client.get(f"/api/v1/video/sessions/{session.pk}/roster/?page_size=1")
    assert response.status_code == 200
    with CaptureQueriesContext(connection) as large:
        response = host_client.get(f"/api/v1/video/sessions/{session.pk}/roster/?page_size=10")
    assert len(response.data["results"]) == 10
    assert len(small) == len(large)
    assert "PRIVATE LEGAL NAME" not in str(response.data) and "@example.test" not in str(
        response.data
    )


@pytest.mark.parametrize("mode", ["audio", "video"])
def test_group_space_replay_lifecycle_and_member_playback(
    host, make_member, fake, mode, settings, tmp_path
):
    from io import BytesIO

    from asgiref.sync import async_to_sync

    from care_continuity import local_media
    from care_continuity.models import LocalCapture, SpaceReplay
    from care_continuity.replays import matches
    from care_continuity.space_worker import reconcile_space
    from community_sessions.services import act_on_session
    from video.webhooks import _is_replay_recorder

    settings.LOCAL_DEVELOPMENT = settings.MOTHERWELL_LOCAL_RECORDING = True
    settings.MOTHERWELL_LOCAL_RECORDING_DIR = tmp_path
    member = make_member()
    now = timezone.now()
    space = CommunitySession.objects.create(
        creator=host,
        submission_id=uuid4(),
        payload_digest=fingerprint_json({}),
        title="Replay check",
        media_mode=mode,
        description_ciphertext=encrypt_json({"description": "Test"}),
        starts_at=now - timedelta(minutes=1),
        ends_at=now + timedelta(minutes=8),
        display_timezone="UTC",
        max_members=4,
        status="scheduled",
    )
    SessionHost.objects.create(session=space, user=host, role="host")
    if mode == "audio":
        room = ready_room(host, space, fake)
    space = act_on_session(
        actor=host, session_id=space.pk, expected_version=space.version, action="start"
    )
    replay = SpaceReplay.objects.get(pk=space.pk)
    if mode == "video":
        pending_room = VideoRoom.objects.get(session=space)
        assert pending_room.status == VideoRoom.Status.PENDING
        assert pending_room.room_name == replay.room
        assert (
            VideoOperation.objects.filter(
                room=pending_room, action=VideoOperation.Action.PROVISION
            ).count()
            == 1
        )
        room = ready_room(host, space, fake)
        assert room.pk == pending_room.pk
    assert room.room_name == replay.room
    audio = b"synthetic audio range payload"
    job = LocalCapture.objects.create(
        room=replay.room, object_key=replay.object_key, phase="active"
    )
    assert _is_replay_recorder(space, room.room_name, {"identity": "rec_" + job.pk.hex})
    assert not _is_replay_recorder(space, room.room_name, {"identity": "rec_" + uuid4().hex})

    class Recorder(local_media.LocalEgress):
        async def start_room_composite_egress(self, request):
            assert request.audio_only and request.file_outputs[0].filepath == replay.object_key
            info = local_media._info(job)
            assert matches(replay, info)
            return info

    recorder = Recorder()

    def tick():
        return async_to_sync(reconcile_space)(space, recorder, None, local_media.LocalStorage())

    assert tick().phase == "recording"
    url = f"/api/v1/calling/space-replays/{space.pk}/play/"
    assert client(member).get(url).status_code == 403
    space = act_on_session(
        actor=host, session_id=space.pk, expected_version=space.version, action="complete"
    )
    tick()
    job.refresh_from_db()
    assert job.stop_requested
    job.size = local_media.seal(
        BytesIO(audio), job.object_key, local_media.destination(job.object_key)
    )
    job.phase, job.duration_ns = "complete", 3_000_000_000
    job.save()
    assert tick().phase == "ready"
    feed = "/api/v1/calling/space-replays/"
    assert [r["id"] for r in client(member).get(feed).data["results"]] == [str(space.pk)]
    response = client(member).get(
        url, HTTP_RANGE="bytes=2-6", HTTP_ACCEPT="audio/mp4, application/json"
    )
    assert response.status_code == 206 and response["Content-Type"] == "audio/mp4"
    assert b"".join(response.streaming_content) == audio[2:7]
    assert client(member).get(url, HTTP_RANGE="bytes=999-").status_code == 416
    assert not SessionRegistration.objects.filter(member=member, session=space).exists()
    SessionRegistration.objects.create(member=member, session=space, status="removed")
    assert client(member).get(url).status_code == 403
    assert client(member).get(feed).data["results"] == []
