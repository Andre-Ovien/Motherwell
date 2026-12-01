from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from community.models import CommunityBlock, CommunityParticipation, CommunityRestriction
from community_sessions.models import CommunitySession, SessionHost, SessionRegistration
from community_sessions.services import registration_action
from core.crypto import encrypt_json, fingerprint_json
from enrollment.models import Enrollment, MemberProfile
from video import operations, services
from video.models import VideoAdmission, VideoOperation

from .test_video import client, connect, ready_room, send_webhook, user, webhook_body, write

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def open_audio(host):
    now = timezone.now()
    row = CommunitySession.objects.create(
        creator=host,
        submission_id=uuid4(),
        payload_digest=fingerprint_json({}),
        title="Synthetic direct audio",
        description_ciphertext=encrypt_json({"description": "Synthetic"}),
        starts_at=now - timedelta(minutes=1),
        ends_at=now + timedelta(hours=1),
        display_timezone="UTC",
        max_members=5,
        status="live",
        media_mode="audio",
    )
    SessionHost.objects.create(session=row, user=host, role="host")
    return row


def test_new_member_can_browse_community_and_join_audio_without_video_registration(
    host, open_audio, session, fake
):
    actor = user()
    assert not MemberProfile.objects.filter(member=actor).exists()
    assert not Enrollment.objects.filter(member=actor).exists()
    rows = client(actor).get("/api/v1/community/sessions/?media_mode=audio")
    assert rows.status_code == 200
    assert [row["id"] for row in rows.data["results"]] == [str(open_audio.pk)]
    assert client(actor).get(f"/api/v1/community/sessions/{open_audio.pk}/").status_code == 200
    assert client(actor).get("/api/v1/community/posts/").status_code == 200
    assert client(actor).get(f"/api/v1/community/sessions/{session.pk}/").status_code == 200
    video = client(actor).get("/api/v1/community/sessions/?media_mode=video")
    assert video.status_code == 200
    assert [row["id"] for row in video.data["results"]] == [str(session.pk)]
    ready_room(host, open_audio, fake)
    assert client(actor).get(f"/api/v1/video/sessions/{open_audio.pk}/room/").status_code == 200
    response = write(actor, f"/api/v1/video/sessions/{open_audio.pk}/admissions/")
    assert response.status_code == 201 and response.data["status"] == "waiting"
    assert (
        SessionRegistration.objects.filter(
            session=open_audio, member=actor, status="registered"
        ).count()
        == 1
    )
    assert write(actor, f"/api/v1/video/sessions/{session.pk}/admissions/").status_code == 403


def test_signed_callback_autoqueues_listener_only_then_host_controls_requested_microphone(
    settings, host, open_audio, fake
):
    room = ready_room(host, open_audio, fake)
    actor = user()
    admission, _ = services.request_admission(actor=actor, session_id=open_audio.pk)
    assert admission.status == "waiting"
    admission = connect(settings, actor, room, admission)
    assert admission.status == "admit_pending" and not admission.desired_speaker
    assert not admission.is_speaker and admission.admitted_at is None
    assert VideoOperation.objects.filter(admission=admission, action="audio_enable").count() == 1
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "admitted" and not admission.is_speaker
    peers = client(actor).get(f"/api/v1/video/sessions/{open_audio.pk}/participants/")
    assert peers.status_code == 200 and peers.data["results"][0]["role"] == "listener"
    requested = services.request_speaker(
        actor=actor, admission_id=admission.pk, expected_version=admission.version, requested=True
    )
    assert requested.speaker_requested and not requested.is_speaker
    services.host_action(
        actor=host, admission_id=admission.pk, expected_version=requested.version, action="promote"
    )
    admission.refresh_from_db()
    assert admission.status == "admit_pending" and not admission.is_speaker
    operations.process_batch()
    admission.refresh_from_db()
    assert admission.status == "admitted" and admission.is_speaker


def test_five_pending_direct_joins_reserve_capacity_and_sixth_is_denied(host, open_audio, fake):
    ready_room(host, open_audio, fake)
    members = [user() for _ in range(6)]
    for actor in members[:5]:
        first = write(actor, f"/api/v1/video/sessions/{open_audio.pk}/admissions/")
        assert first.status_code == 201
        again = write(actor, f"/api/v1/video/sessions/{open_audio.pk}/admissions/")
        assert again.status_code == 200 and again.data["id"] == first.data["id"]
    assert (
        write(members[5], f"/api/v1/video/sessions/{open_audio.pk}/admissions/").status_code == 409
    )
    assert SessionRegistration.objects.filter(session=open_audio, status="registered").count() == 5
    assert VideoAdmission.objects.filter(session=open_audio, status="waiting").count() == 5
    services.leave_admission(
        actor=members[0],
        admission_id=VideoAdmission.objects.get(session=open_audio, user=members[0]).pk,
    )
    assert (
        write(members[5], f"/api/v1/video/sessions/{open_audio.pk}/admissions/").status_code == 409
    )
    operations.process_batch()
    assert (
        write(members[5], f"/api/v1/video/sessions/{open_audio.pk}/admissions/").status_code == 201
    )


@pytest.mark.parametrize("restriction", ["suspended", "opted_out", "unverified"])
def test_direct_audio_keeps_account_and_participation_safety(host, open_audio, fake, restriction):
    ready_room(host, open_audio, fake)
    actor = user()
    if restriction == "suspended":
        CommunityRestriction.objects.create(user=actor, is_suspended=True)
    elif restriction == "opted_out":
        CommunityParticipation.objects.create(user=actor, is_active=False)
    else:
        actor.email_verified_at = None
        actor.save(update_fields=["email_verified_at"])
    assert write(actor, f"/api/v1/video/sessions/{open_audio.pk}/admissions/").status_code == 403
    assert (
        client(actor).get(f"/api/v1/video/sessions/{open_audio.pk}/participants/").status_code
        == 403
    )
    assert not VideoAdmission.objects.filter(session=open_audio, user=actor).exists()


def test_audio_prejoin_participants_are_confirmed_aliases_only_without_reserving(
    settings, host, open_audio, fake
):
    room = ready_room(host, open_audio, fake)
    viewer, peer = user(), user()
    path = f"/api/v1/video/sessions/{open_audio.pk}/participants/"
    assert client(None).get(path).status_code == 401
    empty = client(viewer).get(path)
    assert empty.status_code == 200 and empty.data["results"] == []
    admission, _ = services.request_admission(actor=peer, session_id=open_audio.pk)
    assert client(viewer).get(path).data["results"] == []
    connect(settings, peer, room, admission)
    assert client(viewer).get(path).data["results"] == []
    operations.process_batch()
    response = client(viewer).get(path)
    assert response.status_code == 200 and len(response.data["results"]) == 1
    assert response.data["results"][0]["role"] == "listener"
    assert set(response.data["results"][0]) == {
        "id",
        "identity",
        "member_id",
        "display_name",
        "role",
        "permissions_pending",
    }
    assert peer.email not in str(response.data) and "PRIVATE LEGAL NAME" not in str(response.data)
    assert not VideoAdmission.objects.filter(user=viewer).exists()
    assert not SessionRegistration.objects.filter(member=viewer).exists()
    CommunityBlock.objects.create(blocker=viewer, blocked=peer)
    assert client(viewer).get(path).data["results"] == []
    SessionRegistration.objects.create(session=open_audio, member=viewer, status="removed")
    assert client(viewer).get(path).status_code == 403


def test_video_participant_preview_still_requires_own_confirmed_admission(
    host, session, fake, make_member
):
    ready_room(host, session, fake)
    viewer = make_member()
    SessionRegistration.objects.create(session=session, member=viewer)
    assert (
        client(viewer).get(f"/api/v1/video/sessions/{session.pk}/participants/").status_code == 409
    )
    assert not VideoAdmission.objects.filter(user=viewer).exists()


@pytest.mark.parametrize("old_pending", [False, True])
def test_old_leave_and_ack_never_cancel_a_newer_audio_registration(
    host, open_audio, fake, old_pending
):
    ready_room(host, open_audio, fake)
    actor = user()
    old, _ = services.request_admission(actor=actor, session_id=open_audio.pk)
    path = f"/api/v1/video/admissions/{old.pk}/leave/"
    original_key = str(uuid4())
    assert write(actor, path, key=original_key).status_code == 202
    row = SessionRegistration.objects.get(session=open_audio, member=actor)
    assert row.status == "registered", "A queued removal must not release the booking."
    if old_pending:
        row = registration_action(
            actor=actor, session_id=open_audio.pk, expected_version=row.version, action="cancel"
        )
    else:
        operations.process_batch()
        old.refresh_from_db()
        assert old.status == "revoked"
        row.refresh_from_db()
        assert row.status == "cancelled"
    row = registration_action(
        actor=actor, session_id=open_audio.pk, expected_version=row.version, action="register"
    )
    new_version = row.version
    fresh = None
    if not old_pending:
        fresh, _ = services.request_admission(actor=actor, session_id=open_audio.pk)
        assert fresh.pk != old.pk
    # Both an exact successful replay and a new intention addressing the old
    # admission must leave the newer registration unchanged.
    assert write(actor, path, key=original_key).status_code == 202
    assert write(actor, path).status_code == 202
    if old_pending:
        operations.process_batch()
    row.refresh_from_db()
    assert row.status == "registered" and row.version == new_version
    if fresh:
        fresh.refresh_from_db()
        assert fresh.status == "waiting"


def test_abrupt_disconnect_releases_direct_join_booking_only_after_provider_ack(
    settings, host, open_audio, fake
):
    room = ready_room(host, open_audio, fake)
    members = [user() for _ in range(6)]
    admissions = [
        services.request_admission(actor=actor, session_id=open_audio.pk)[0]
        for actor in members[:5]
    ]
    first = connect(settings, members[0], room, admissions[0])
    operations.process_batch()
    assert (
        send_webhook(settings, webhook_body(room, first, event="participant_left")).status_code
        == 200
    )
    fake.fail.add("revoke")
    operations.process_batch()
    assert SessionRegistration.objects.filter(session=open_audio, status="registered").count() == 5
    assert (
        write(members[5], f"/api/v1/video/sessions/{open_audio.pk}/admissions/").status_code == 409
    )
    fake.fail.clear()
    VideoOperation.objects.filter(admission=first, action="revoke").update(
        available_at=timezone.now()
    )
    operations.process_batch()
    assert (
        SessionRegistration.objects.get(session=open_audio, member=members[0]).status == "cancelled"
    )
    assert (
        write(members[5], f"/api/v1/video/sessions/{open_audio.pk}/admissions/").status_code == 201
    )


def test_direct_audio_preserves_mutual_block_and_host_only_controls(host, open_audio, fake):
    ready_room(host, open_audio, fake)
    first, second = user(), user()
    services.request_admission(actor=first, session_id=open_audio.pk)
    CommunityBlock.objects.create(blocker=second, blocked=first)
    assert write(second, f"/api/v1/video/sessions/{open_audio.pk}/admissions/").status_code == 409
    assert write(first, f"/api/v1/video/sessions/{open_audio.pk}/provision/").status_code == 403
