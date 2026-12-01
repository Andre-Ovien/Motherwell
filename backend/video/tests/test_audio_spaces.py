from datetime import timedelta
from uuid import uuid4

import jwt
import pytest
from django.db import DatabaseError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from community import services as community_services
from community.models import CommunityParticipation
from community_sessions import services as session_services
from community_sessions.exceptions import SessionConflict
from community_sessions.models import CommunitySession, SessionHost, SessionRegistration
from core.crypto import encrypt_json, fingerprint_json
from video import operations, provider, services
from video.models import VideoOperation

from .test_video import (
    client,
    connect,
    member_admission,
    ready_room,
    send_webhook,
    webhook_body,
    write,
)

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def audio_session(host):
    now = timezone.now()
    row = CommunitySession.objects.create(
        creator=host,
        submission_id=uuid4(),
        payload_digest=fingerprint_json({}),
        title="Synthetic audio Space",
        description_ciphertext=encrypt_json({"description": "Synthetic fixture"}),
        starts_at=now - timedelta(minutes=1),
        ends_at=now + timedelta(hours=1),
        display_timezone="UTC",
        max_members=2,
        status="live",
    )
    SessionHost.objects.create(session=row, user=host, role="host")
    return row


def admit(host, admission):
    if not admission.is_host and admission.status == "admit_pending":
        return admission  # Signed audio callback already queued listener access.
    return services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="admit"
    )


def connected_listener(settings, host, audio_session, fake, make_member):
    room = ready_room(host, audio_session, fake)
    member = make_member()
    admission = connect(settings, member, room, member_admission(member, audio_session))
    admission = admit(host, admission)
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "admitted" and not admission.is_speaker
    return member, admission


def test_capability_is_safe_configuration_state_not_a_connection(settings, host):
    settings.VIDEO_ENABLED = False
    response = client(host).get("/api/v1/video/capabilities/")
    assert response.status_code == 200
    assert response.data == {
        "enabled": False,
        "provider_configured": True,
        "supported_media_modes": ["audio", "video"],
    }
    settings.LIVEKIT_API_SECRET = ""
    assert client(host).get("/api/v1/video/capabilities/").data["provider_configured"] is False
    assert client(None).get("/api/v1/video/capabilities/").status_code == 401


def test_audio_waiting_credentials_deny_all_media_and_bind_mode(
    settings, host, audio_session, fake, make_member
):
    ready_room(host, audio_session, fake)
    member = make_member()
    admission = member_admission(member, audio_session)
    response = write(member, f"/api/v1/video/admissions/{admission.pk}/credentials/")
    assert response.status_code == 200
    assert response.data["media_mode"] == "audio" and response.data["media_enabled"] is False
    token = jwt.decode(response.data["token"], settings.LIVEKIT_API_SECRET, algorithms=["HS256"])
    assert token["video"]["canPublishSources"] == ["microphone"]
    assert token["attributes"] == {"motherwell.media_mode": "audio"}
    assert all(
        token["video"][key] is False
        for key in ["canPublish", "canSubscribe", "canPublishData", "roomAdmin"]
    )
    assert not admission.is_speaker and not admission.desired_speaker


@pytest.mark.parametrize("withdrawal", ["session_expired", "disabled", "unconfigured"])
def test_own_poll_reconciles_withdrawn_audio_access_without_waiting_for_worker(
    settings, host, audio_session, fake, make_member, monkeypatch, withdrawal
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    original_version = admission.version
    if withdrawal == "session_expired":
        now = audio_session.ends_at + timedelta(seconds=1)
        monkeypatch.setattr(services.timezone, "now", lambda: now)
    elif withdrawal == "disabled":
        settings.VIDEO_ENABLED = False
    else:
        settings.LIVEKIT_API_SECRET = ""
    participants = client(member).get(f"/api/v1/video/sessions/{audio_session.pk}/participants/")
    assert participants.status_code == (409 if withdrawal == "session_expired" else 503)
    before_io = list(fake.calls)
    path = f"/api/v1/video/admissions/{admission.pk}/"
    response = client(member).get(path)
    assert response.status_code == 200
    assert response.data["status"] == "revoke_pending"
    assert response.data["enforcement_pending"] is True
    assert response.data["version"] == original_version + 1
    assert fake.calls == before_io, "An admission read must never perform provider IO."
    again = client(member).get(path)
    assert again.data == response.data
    assert VideoOperation.objects.filter(admission=admission, action="revoke").count() == 1
    admission.refresh_from_db()
    assert admission.revoked_at is None, "Queued removal is not a confirmed remote disconnect."


def test_host_bootstrap_uses_signed_connection_and_confirmed_microphone_grant(
    settings, host, audio_session, fake
):
    room = ready_room(host, audio_session, fake)
    admission, _ = services.request_admission(actor=host, session_id=audio_session.pk)
    action_path = f"/api/v1/video/admissions/{admission.pk}/actions/"
    premature = write(host, action_path, {"expected_version": admission.version, "action": "admit"})
    assert premature.status_code == 409
    connect(settings, host, room, admission)
    roster = client(host).get(f"/api/v1/video/sessions/{audio_session.pk}/roster/")
    assert roster.status_code == 200 and len(roster.data["results"]) == 1
    own = roster.data["results"][0]
    assert own["id"] == str(admission.pk) and own["participant_sid"] and own["connected_at"]
    queued = write(host, action_path, {"expected_version": own["version"], "action": "admit"})
    assert queued.status_code == 202
    assert queued.data["role"] == "host" and queued.data["permissions_pending"] is True
    assert queued.data["status"] == "admit_pending"
    operations.process_batch()
    confirmed = client(host).get(f"/api/v1/video/admissions/{admission.pk}/")
    assert confirmed.data["status"] == "admitted"
    assert confirmed.data["permissions_pending"] is False
    admission.refresh_from_db()
    assert admission.is_speaker is True
    assert provider.media_permissions("audio", admission.is_speaker)["can_publish_sources"] == [2]


def test_signed_connection_abort_revokes_waiting_identity_without_grant_or_early_release(
    settings, host, audio_session, fake, make_member
):
    room = ready_room(host, audio_session, fake)
    member = make_member()
    admission = member_admission(member, audio_session)
    services.issue_credentials(actor=member, admission_id=admission.pk)
    raw = webhook_body(room, admission, event="participant_connection_aborted")
    assert send_webhook(settings, raw).status_code == 200
    assert send_webhook(settings, raw).status_code == 200
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and not admission.participant_sid
    assert admission.revocation_reason == "provider_connection_aborted"
    assert not admission.admitted_at and not admission.is_speaker and not admission.revoked_at
    assert VideoOperation.objects.filter(admission=admission, action="revoke").count() == 1
    fake.fail.add("revoke")
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoke_pending"
    fake.fail.clear()
    VideoOperation.objects.filter(admission=admission, action="revoke").update(
        available_at=timezone.now()
    )
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"

    assert (
        SessionRegistration.objects.get(session=audio_session, member=member).status == "cancelled"
    )


def test_old_abort_sid_cannot_revoke_a_current_confirmed_participant(
    settings, host, audio_session, fake, make_member
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    room = admission.session.video_room
    raw = webhook_body(room, admission, event="participant_connection_aborted", sid="PA_stale")
    assert send_webhook(settings, raw).status_code == 200
    admission.refresh_from_db()
    assert admission.status == "admitted"
    assert not VideoOperation.objects.filter(admission=admission, action="revoke").exists()


@pytest.mark.parametrize("credential_issued", [False, True])
def test_expired_unverified_waiting_connection_cannot_extend_credential_and_is_reconciled(
    settings, host, audio_session, fake, make_member, monkeypatch, credential_issued
):
    ready_room(host, audio_session, fake)
    member = make_member()
    admission = member_admission(member, audio_session)
    if credential_issued:
        services.issue_credentials(actor=member, admission_id=admission.pk)
        admission.refresh_from_db()
    deadline = admission.credential_expires_at or admission.created_at + timedelta(seconds=120)
    now = deadline + timedelta(seconds=1)
    monkeypatch.setattr(services.timezone, "now", lambda: now)
    credentials = write(member, f"/api/v1/video/admissions/{admission.pk}/credentials/")
    assert credentials.status_code == 409
    assert operations.reconcile_eligibility() == 1
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and not admission.revoked_at
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"
    assert (
        SessionRegistration.objects.get(session=audio_session, member=member).status == "cancelled"
    )


def test_initial_token_expiry_does_not_revoke_a_signed_connected_waiting_host(
    settings, host, audio_session, fake, make_member, monkeypatch
):
    room = ready_room(host, audio_session, fake)
    admission = connect(
        settings, host, room, services.request_admission(actor=host, session_id=audio_session.pk)[0]
    )
    now = admission.credential_expires_at + timedelta(seconds=1)
    monkeypatch.setattr(services.timezone, "now", lambda: now)
    assert operations.reconcile_eligibility() == 1
    admission.refresh_from_db()
    assert admission.status == "waiting" and admission.participant_sid
    response = client(host).get(f"/api/v1/video/admissions/{admission.pk}/")
    assert response.data["status"] == "waiting" and response.data["enforcement_pending"] is False


def test_timely_credential_renewal_cannot_extend_never_verified_reservation(
    settings, host, audio_session, fake, make_member, monkeypatch
):
    ready_room(host, audio_session, fake)
    member = make_member()
    admission = member_admission(member, audio_session)
    deadline = admission.created_at + timedelta(seconds=120)
    clock = [admission.created_at + timedelta(seconds=80)]
    monkeypatch.setattr(services.timezone, "now", lambda: clock[0])

    def mint_bounded_token(room_name, identity, ttl, *, media_mode):
        return (
            "wss://synthetic.livekit.cloud",
            "synthetic-token-not-used-for-connection",
            int((clock[0] + timedelta(seconds=ttl)).timestamp()),
        )

    monkeypatch.setattr(provider, "join_token", mint_bounded_token)
    for elapsed in [80, 100]:
        clock[0] = admission.created_at + timedelta(seconds=elapsed)
        issued = services.issue_credentials(actor=member, admission_id=admission.pk)
        admission.refresh_from_db()
        assert admission.credential_expires_at <= deadline
        assert issued["expires_at"] == admission.credential_expires_at.isoformat()
    admission.refresh_from_db()
    assert admission.status == "waiting" and not admission.participant_sid
    clock[0] = deadline + timedelta(seconds=1)
    response = write(member, f"/api/v1/video/admissions/{admission.pk}/credentials/")
    assert response.status_code == 409
    assert operations.reconcile_eligibility() == 1
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and not admission.revoked_at


def test_listener_request_host_promotion_and_demotion_are_provider_confirmed(
    settings, host, audio_session, fake, make_member
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    request_path = f"/api/v1/video/admissions/{admission.pk}/speaker-request/"
    result = write(member, request_path, {"expected_version": admission.version, "requested": True})
    assert result.status_code == 200 and result.data["speaker_requested"] is True
    assert result.data["role"] == "listener"
    admission.refresh_from_db()
    promoted = services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="promote"
    )
    assert promoted.status == "admit_pending" and not promoted.is_speaker
    pending = client(member).get(f"/api/v1/video/admissions/{admission.pk}/").data
    assert pending["permissions_pending"] is True and pending["role"] == "listener"
    peers = client(member).get(f"/api/v1/video/sessions/{audio_session.pk}/participants/")
    assert peers.status_code == 200 and peers.data["results"][0]["role"] == "listener"
    assert "PRIVATE LEGAL NAME" not in str(peers.data) and member.email not in str(peers.data)
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "admitted" and admission.is_speaker
    admitted_at = admission.admitted_at
    services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="demote"
    )
    admission.refresh_from_db()
    assert admission.is_speaker and not admission.desired_speaker
    operations.process_batch()
    admission.refresh_from_db()
    assert (
        not admission.is_speaker
        and admission.status == "admitted"
        and admission.admitted_at == admitted_at
    )


@pytest.mark.parametrize("sources", [[1, 2], [], [2, 3], [2, 2], [True]])
def test_audio_speaker_ack_rejects_camera_unrestricted_or_invalid_sources(
    settings, host, audio_session, fake, make_member, monkeypatch, sources
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="promote"
    )

    def unsafe_enable(name, identity, **kwargs):
        permission = provider.media_permissions("audio", True)
        permission["can_publish_sources"] = sources
        return {"sid": admission.participant_sid, "permission": permission}

    monkeypatch.setattr(fake, "enable", unsafe_enable)
    operations.process_batch(limit=1)
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and not admission.is_speaker
    assert VideoOperation.objects.filter(admission=admission, action="revoke").exists()


def test_demotion_transport_failure_revokes_instead_of_leaving_speaker_grant(
    settings, host, audio_session, fake, make_member
):
    _, admission = connected_listener(settings, host, audio_session, fake, make_member)
    services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="promote"
    )
    operations.process_batch()
    admission.refresh_from_db()
    services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="demote"
    )
    fake.fail.add("enable")
    operations.process_batch(limit=1)
    admission.refresh_from_db()
    assert admission.status == "revoke_pending"
    assert admission.revocation_reason == "speaker_demotion_unconfirmed"


def test_stale_speaker_ack_after_leave_never_restores_access(
    settings, host, audio_session, fake, make_member
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    services.host_action(
        actor=host, admission_id=admission.pk, expected_version=admission.version, action="promote"
    )
    operation = operations.claim_operation()
    result = operations.execute(operation)
    services.leave_admission(actor=member, admission_id=admission.pk)
    operations.finish(operation, result=result)
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and not admission.is_speaker


def test_speaker_controls_reject_self_grants_other_member_and_stale_versions(
    settings, host, audio_session, fake, make_member
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    assert (
        write(
            member,
            f"/api/v1/video/admissions/{admission.pk}/actions/",
            {"expected_version": admission.version, "action": "promote"},
        ).status_code
        == 403
    )
    other = make_member()
    path = f"/api/v1/video/admissions/{admission.pk}/speaker-request/"
    assert (
        write(other, path, {"expected_version": admission.version, "requested": True}).status_code
        == 404
    )
    assert (
        write(
            member, path, {"expected_version": admission.version - 1, "requested": True}
        ).status_code
        == 409
    )


def test_speaker_request_replay_rechecks_current_version_and_cancellation(
    settings, host, audio_session, fake, make_member
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    path = f"/api/v1/video/admissions/{admission.pk}/speaker-request/"
    body = {"expected_version": admission.version, "requested": True}
    key = str(uuid4())
    first = write(member, path, body, key=key)
    assert first.status_code == 200
    assert write(member, path, body, key=key).json() == first.json()
    admission.refresh_from_db()
    assert (
        write(member, path, {"expected_version": admission.version, "requested": False}).status_code
        == 200
    )
    assert write(member, path, body, key=key).status_code == 409


def test_audio_host_admission_receives_only_microphone_permission(
    settings, host, audio_session, fake
):
    room = ready_room(host, audio_session, fake)
    admission, _ = services.request_admission(actor=host, session_id=audio_session.pk)
    admission = connect(settings, host, room, admission)
    admission = admit(host, admission)
    operation = operations.claim_operation()
    assert operation.action == "audio_enable"
    result = operations.execute(operation)
    assert result["permission"]["can_publish_sources"] == [2]
    operations.finish(operation, result=result)
    admission.refresh_from_db()
    assert admission.is_host and admission.is_speaker and admission.status == "admitted"


def test_legacy_video_enable_operation_cannot_grant_audio_permissions(
    settings, host, audio_session, fake, make_member
):
    room = ready_room(host, audio_session, fake)
    member = make_member()
    admission = connect(settings, member, room, member_admission(member, audio_session))
    admit(host, admission)
    operation = VideoOperation.objects.get(admission=admission, action="audio_enable")
    # Simulate a legacy/misrouted operation. A current worker must revoke rather
    # than send the broad legacy camera+microphone update for an audio room.
    VideoOperation.objects.filter(pk=operation.pk).update(action="enable")
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and not admission.is_speaker
    assert not any(call[0] == "enable" for call in fake.calls)
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"


def test_audio_provider_permission_payload_is_microphone_only_for_host_and_speaker(
    host, monkeypatch
):
    adapter = provider.LiveKitCloudProvider()
    calls = []
    monkeypatch.setattr(
        adapter, "_call", lambda method, payload, **kwargs: calls.append((method, payload)) or {}
    )
    for speaker in [False, True]:
        adapter.enable("mw_synthetic", "ad_synthetic", media_mode="audio", is_speaker=speaker)
        permission = calls[-1][1]["permission"]
        assert permission["can_publish"] == speaker and permission["can_subscribe"] is True
        assert permission["can_publish_sources"] == ([2] if speaker else [])
    adapter.enable("mw_synthetic", "ad_synthetic", media_mode="video", is_speaker=True)
    assert calls[-1][1]["permission"]["can_publish_sources"] == [1, 2]


def test_raw_mode_upgrade_and_unacknowledged_role_change_are_rejected(
    settings, host, audio_session, fake, make_member
):
    _, admission = connected_listener(settings, host, audio_session, fake, make_member)
    with pytest.raises(DatabaseError), transaction.atomic():
        CommunitySession.objects.filter(pk=audio_session.pk).update(
            media_mode="video", version=F("version") + 1
        )
    with pytest.raises(DatabaseError), transaction.atomic():
        type(admission).objects.filter(pk=admission.pk).update(
            is_speaker=True, version=F("version") + 1
        )


def test_session_creation_default_audio_explicit_video_and_immutable_api_mode(host):
    starts = timezone.now() + timedelta(days=2)
    fields = dict(
        actor=host,
        title="Synthetic",
        description="Synthetic",
        starts_at=starts,
        ends_at=starts + timedelta(hours=1),
        display_timezone="UTC",
        max_members=2,
        host_ids=[host.pk],
    )
    session, created = session_services.create_session(submission_id=uuid4(), **fields)
    assert created and session.media_mode == "audio"
    video, created = session_services.create_session(
        submission_id=uuid4(), media_mode="video", **fields
    )
    assert created and video.media_mode == "video"
    changes = {key: value for key, value in fields.items() if key != "actor"}
    with pytest.raises(ValidationError):
        session_services.act_on_session(
            actor=host,
            session_id=session.pk,
            expected_version=session.version,
            action="update",
            changes={**changes, "media_mode": "video"},
        )


def test_session_mode_filter_runs_before_pagination_and_combines_mine(
    host, session, audio_session, make_member
):
    member = make_member()
    SessionRegistration.objects.create(session=audio_session, member=member)
    path = "/api/v1/community/sessions/"
    response = client(member).get(path, {"media_mode": "audio", "scope": "mine"})
    assert response.status_code == 200 and [row["id"] for row in response.data["results"]] == [
        str(audio_session.pk)
    ]
    response = client(member).get(path, {"media_mode": "video"})
    assert response.status_code == 200 and [row["id"] for row in response.data["results"]] == [
        str(session.pk)
    ]
    assert client(member).get(path, {"media_mode": "camera"}).status_code == 400


def test_legacy_creation_retry_preserves_video_and_cannot_upgrade_mode(host):
    start = timezone.now() + timedelta(days=3)
    fields = {
        "title": "Legacy synthetic session",
        "description": "Synthetic",
        "starts_at": start,
        "ends_at": start + timedelta(hours=1),
        "display_timezone": "UTC",
        "max_members": 2,
        "host_ids": [host.pk],
    }
    legacy_payload = {
        **fields,
        "starts_at": fields["starts_at"].isoformat(),
        "ends_at": fields["ends_at"].isoformat(),
        "host_ids": [str(host.pk)],
    }
    session = CommunitySession.objects.create(
        creator=host,
        submission_id=uuid4(),
        payload_digest=fingerprint_json(legacy_payload),
        media_mode="video",
        description_ciphertext=encrypt_json({"description": fields["description"]}),
        **{key: value for key, value in fields.items() if key not in {"description", "host_ids"}},
    )
    result, created = session_services.create_session(
        actor=host, submission_id=session.submission_id, **fields
    )
    assert not created and result.pk == session.pk and result.media_mode == "video"
    with pytest.raises(SessionConflict):
        session_services.create_session(
            actor=host, submission_id=session.submission_id, media_mode="audio", **fields
        )
    assert CommunitySession.objects.count() == 1


@pytest.mark.parametrize("source", ["service", "raw_insert", "raw_update"])
def test_community_leave_revokes_audio_and_rejoin_never_revives_old_permissions(
    settings, host, audio_session, fake, make_member, source
):
    member, admission = connected_listener(settings, host, audio_session, fake, make_member)
    if source == "service":
        result = community_services.change_participation(
            actor=member, expected_version=0, is_joined=False
        )
        assert result["video_enforcement_pending"] is True
    elif source == "raw_insert":
        CommunityParticipation.objects.create(user=member, is_active=False)
    else:
        row = CommunityParticipation.objects.create(user=member, is_active=True)
        CommunityParticipation.objects.filter(pk=row.pk).update(is_active=False, version=2)
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and admission.revocation_reason == "community_left"
    assert (
        client(member).get(f"/api/v1/video/sessions/{audio_session.pk}/participants/").status_code
        == 403
    )
    fake.fail.add("revoke")
    operations.process_batch(limit=1)
    assert community_services.participation_state(member)["video_enforcement_pending"] is True
    state = community_services.participation_state(member)
    community_services.change_participation(
        actor=member, expected_version=state["version"], is_joined=True
    )
    admission.refresh_from_db()
    assert admission.status == "revoke_pending"
    fake.fail.clear()
    VideoOperation.objects.filter(action="revoke").update(available_at=timezone.now())
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "revoked"
    assert community_services.participation_state(member)["video_enforcement_pending"] is False
    fresh, created = services.request_admission(actor=member, session_id=audio_session.pk)
    assert (
        created and fresh.pk != admission.pk and fresh.status == "waiting" and not fresh.is_speaker
    )
