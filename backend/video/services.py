import time
import uuid
from datetime import UTC, datetime, timedelta

from django.db import transaction
from django.db.models import Exists, F, OuterRef
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from accounts.models import User
from community import policy
from core.audit import record_event

from . import provider
from .exceptions import VideoConflict, VideoUnavailable
from .models import VideoAdmission, VideoOperation, VideoRoom

ACTIVE_STATUSES = [
    VideoAdmission.Status.WAITING,
    VideoAdmission.Status.ADMIT_PENDING,
    VideoAdmission.Status.ADMITTED,
    VideoAdmission.Status.REVOKE_PENDING,
]


def waiting_connection_expired(admission):
    """Only an unverified connection expires; connected waiting users do not.

    A never-verified reservation is bounded to 120 seconds from creation.
    An issued credential can shorten, but never extend, that lease. Capacity
    remains reserved until Cloud ACKs revocation, including when the
    participant never completed connection.
    """
    if admission.status != VideoAdmission.Status.WAITING or admission.participant_sid:
        return False
    deadline = admission.created_at + timedelta(seconds=120)
    if admission.credential_expires_at:
        deadline = min(deadline, admission.credential_expires_at)
    return timezone.now() >= deadline


def _session_model():
    from community_sessions.models import CommunitySession

    return CommunitySession


def _is_host(actor, session_id):
    from community_sessions.models import SessionHost

    return (
        policy.is_moderator(actor)
        and SessionHost.objects.filter(session_id=session_id, user_id=actor.pk).exists()
    )


def require_host(actor, session_id):
    actor = policy.require_moderator(actor)
    if not _is_host(actor, session_id):
        raise PermissionDenied("An assigned session host is required.")
    return actor


def _eligibility(actor, session, *, host=False, require_registration=True):
    from community_sessions.models import SessionRegistration

    if host:
        return require_host(actor, session.pk)
    actor = (
        policy.require_audio_member(actor)
        if session.media_mode == "audio"
        else policy.require_member(actor)
    )
    if session.media_mode == "audio" and not require_registration:
        if SessionRegistration.objects.filter(
            session=session, member=actor, status="removed"
        ).exists():
            raise PermissionDenied("A moderator must reinstate access before joining.")
        return actor
    if not SessionRegistration.objects.filter(
        session=session, member=actor, status="registered"
    ).exists():
        raise PermissionDenied("An active session registration is required.")
    return actor


def _live(session):
    now = timezone.now()
    if session.status != "live" or not session.starts_at <= now < session.ends_at:
        raise VideoConflict("The session is not open for video access.")


def _lock_actor(actor):
    actor = get_object_or_404(User.objects.select_for_update(no_key=True), pk=actor.pk)
    if not actor.is_active or actor.email_verified_at is None:
        raise PermissionDenied("Video access is unavailable.")
    return actor


def _locked_session(session_id):
    return get_object_or_404(_session_model().objects.select_for_update(), pk=session_id)


def _enable_action(session):
    # Older workers understand only `enable`, which allowed camera + mic.
    # A distinct action makes audio fail closed during mixed-version rollout.
    return (
        VideoOperation.Action.AUDIO_ENABLE
        if session.media_mode == "audio"
        else VideoOperation.Action.ENABLE
    )


def _operation(room, action, *, admission=None):
    version = admission.version if admission else room.version
    key = f"{room.pk}:{room.room_name}:{action}:{admission.pk if admission else 'room'}:{version}"
    operation, _ = VideoOperation.objects.get_or_create(
        dedupe_key=key,
        defaults={
            "room": room,
            "room_name": admission.room_name if admission else room.room_name,
            "admission": admission,
            "action": action,
            "target_version": version,
            "available_at": timezone.now(),
        },
    )
    return operation


def _block_conflict(actor, session_id, *, exclude=None):
    blocked = policy.blocked_member_ids(actor)
    rows = VideoAdmission.objects.filter(
        session_id=session_id, user_id__in=blocked, status__in=ACTIVE_STATUSES
    )
    if exclude:
        rows = rows.exclude(pk=exclude)
    if rows.exists():
        raise VideoConflict("This session is unavailable for your participation.")


def _room_safe(room):
    if room.status != VideoRoom.Status.READY:
        raise VideoConflict("Video room is not ready.")
    if VideoAdmission.objects.filter(
        session_id=room.session_id, status=VideoAdmission.Status.REVOKE_PENDING
    ).exists():
        raise VideoConflict("Video safety enforcement is pending. Retry after confirmation.")


@transaction.atomic
def provision_room(*, actor, session_id):
    provider.configuration()
    actor = _lock_actor(actor)
    with policy.policy_lock():
        session = _locked_session(session_id)
        require_host(actor, session.pk)
        if session.status not in {"scheduled", "live"} or session.ends_at <= timezone.now():
            raise VideoConflict("This session cannot be provisioned.")
        room = VideoRoom.objects.select_for_update().filter(session=session).first()
        if room and room.status in {VideoRoom.Status.PENDING, VideoRoom.Status.READY}:
            return room
        if room and (
            room.status != VideoRoom.Status.CLOSED
            or room.operations.filter(status__in=["pending", "running", "failed"]).exists()
        ):
            raise VideoConflict("Previous video enforcement has not completed.")
        from care_continuity.models import SpaceReplay

        replay_room = (
            SpaceReplay.objects.filter(session_id=session.pk, phase="enabled")
            .values_list("room", flat=True)
            .first()
        )
        name = replay_room or f"mw_{uuid.uuid4().hex}"
        if room is None:
            room = VideoRoom.objects.create(session=session, room_name=name)
        else:
            room.room_name = name
            room.status = VideoRoom.Status.PENDING
            room.provider_sid = ""
            room.version += 1
            room.save(
                update_fields=["room_name", "status", "provider_sid", "version", "updated_at"]
            )
        _operation(room, VideoOperation.Action.PROVISION)
        record_event(actor, "video.room.requested", room, {"session_id": str(session.pk)})
        return room


@transaction.atomic
def request_admission(*, actor, session_id):
    provider.configuration()
    actor = _lock_actor(actor)
    with policy.policy_lock():
        session = _locked_session(session_id)
        host = _is_host(actor, session.pk)
        registration = None
        if session.media_mode == "audio" and not host:
            from community_sessions.models import SessionRegistration
            from community_sessions.services import registration_action

            registration = SessionRegistration.objects.filter(session=session, member=actor).first()
            registration = registration_action(
                actor=actor,
                session_id=session.pk,
                expected_version=registration.version if registration else 0,
                action="register",
            )
        actor = _eligibility(actor, session, host=host)
        _live(session)
        room = get_object_or_404(VideoRoom.objects.select_for_update(), session=session)
        _room_safe(room)
        current = VideoAdmission.objects.filter(
            session=session, user=actor, status__in=ACTIVE_STATUSES
        ).first()
        if current is not None:
            if current.status == VideoAdmission.Status.REVOKE_PENDING:
                raise VideoConflict("Previous video access is being revoked.")
            return current, False
        if not host:
            _block_conflict(actor, session.pk)
            count = VideoAdmission.objects.filter(
                session=session, is_host=False, status__in=ACTIVE_STATUSES
            ).count()
            if count >= session.max_members:
                raise VideoConflict("Video capacity is currently reserved.")
        admission = VideoAdmission.objects.create(
            session=session,
            user=actor,
            is_host=host,
            desired_speaker=host or session.media_mode == "video",
            room_name=room.room_name,
            identity=f"ad_{uuid.uuid4().hex}",
        )
        record_event(actor, "video.admission.requested", admission, {"session_id": str(session.pk)})
        if registration is not None:
            record_event(
                actor,
                "video.audio.registration_bound",
                admission,
                {"version": registration.version},
            )
        return admission, True


def _locked_own_admission(actor, admission_id):
    reference = get_object_or_404(
        VideoAdmission.objects.only("id", "session_id"), pk=admission_id, user=actor
    )
    session = _locked_session(reference.session_id)
    admission = get_object_or_404(
        VideoAdmission.objects.select_for_update(), pk=admission_id, user=actor
    )
    return session, admission


@transaction.atomic
def issue_credentials(*, actor, admission_id):
    actor = _lock_actor(actor)
    with policy.policy_lock():
        session, admission = _locked_own_admission(actor, admission_id)
        _eligibility(actor, session, host=admission.is_host)
        _live(session)
        room = get_object_or_404(VideoRoom.objects.select_for_update(), session=session)
        _room_safe(room)
        if (
            admission.status != VideoAdmission.Status.WAITING
            or admission.room_name != room.room_name
            or waiting_connection_expired(admission)
        ):
            raise VideoConflict("Request fresh access after the current admission is released.")
        if not admission.is_host:
            _block_conflict(actor, session.pk, exclude=admission.pk)
        ttl = min(120, max(30, int(getattr(provider.settings, "VIDEO_TOKEN_TTL_SECONDS", 120))))
        now = timezone.now()
        connection_deadline = admission.created_at + timedelta(seconds=120)
        ttl = min(ttl, int((min(session.ends_at, connection_deadline) - now).total_seconds()))
        if ttl < 5:
            raise VideoConflict("The session or unconfirmed connection window is ending.")
        url, token, expires = provider.join_token(
            admission.room_name, admission.identity, ttl, media_mode=session.media_mode
        )
        admission.credential_issued_at = timezone.now()
        admission.credential_expires_at = datetime.fromtimestamp(expires, tz=UTC)
        admission.version += 1
        admission.save(
            update_fields=["credential_issued_at", "credential_expires_at", "version", "updated_at"]
        )
        record_event(
            actor,
            "video.credentials.issued",
            admission,
            {"session_id": str(session.pk), "version": admission.version},
        )
        return {
            "admission_id": str(admission.pk),
            "admission_version": admission.version,
            "url": url,
            "token": token,
            "expires_at": admission.credential_expires_at.isoformat(),
            "media_enabled": False,
            "media_mode": session.media_mode,
        }


def check_admission_access(actor, admission_id, *, credentials=False):
    """Replay guard; never rely on a cached eligibility decision."""
    with policy.policy_lock():
        session, admission = _locked_own_admission(actor, admission_id)
        _eligibility(actor, session, host=admission.is_host)
        if credentials:
            _live(session)
            room = get_object_or_404(VideoRoom.objects.select_for_update(), session=session)
            _room_safe(room)
            if admission.status != VideoAdmission.Status.WAITING:
                raise VideoConflict()
            if waiting_connection_expired(admission):
                raise VideoConflict(
                    "The unconfirmed connection expired. Release it before rejoining."
                )
            if not admission.is_host:
                _block_conflict(actor, session.pk, exclude=admission.pk)
        return admission


@transaction.atomic
def read_own_admission(*, actor, admission_id):
    """Reconcile an owner's current grant before presenting it as usable.

    Time/configuration can change without a database invalidation trigger. A
    polling client must stop using media while remote revocation is pending,
    rather than waiting for the next periodic reconciliation batch.
    """
    actor = _lock_actor(actor)
    with policy.policy_lock():
        session, admission = _locked_own_admission(actor, admission_id)
        if admission.status in {
            VideoAdmission.Status.REVOKE_PENDING,
            VideoAdmission.Status.REVOKED,
        }:
            return admission
        try:
            provider.configuration()
            _eligibility(actor, session, host=admission.is_host)
            _live(session)
            if waiting_connection_expired(admission):
                raise VideoConflict("The unconfirmed connection expired.")
            if not admission.is_host:
                _block_conflict(actor, session.pk, exclude=admission.pk)
        except (PermissionDenied, VideoConflict, VideoUnavailable):
            _queue_revoke(admission, "eligibility_changed")
            record_event(actor, "video.admission.read_revocation_requested", admission)
        return admission


def _queue_revoke(admission, reason_code):
    if admission.status == VideoAdmission.Status.REVOKED:
        return False
    if admission.status != VideoAdmission.Status.REVOKE_PENDING:
        admission.status = VideoAdmission.Status.REVOKE_PENDING
        admission.version += 1
        admission.revocation_requested_at = timezone.now()
        admission.revocation_reason = reason_code[:64]
        admission.save(
            update_fields=[
                "status",
                "version",
                "revocation_requested_at",
                "revocation_reason",
                "updated_at",
            ]
        )
    room = VideoRoom.objects.get(session_id=admission.session_id)
    _operation(room, VideoOperation.Action.REVOKE, admission=admission)
    return True


def invalidate_participant(session_id, user_id, reason_code="participant_removed"):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Video invalidation requires an atomic transaction.")
    rows = list(
        VideoAdmission.objects.select_for_update()
        .filter(session_id=session_id, user_id=user_id, status__in=ACTIVE_STATUSES)
        .order_by("id")
    )
    return sum(bool(_queue_revoke(row, reason_code)) for row in rows)


def invalidate_community_user(user_id, reason_code="community_eligibility_changed"):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Video invalidation requires an atomic transaction.")
    rows = VideoAdmission.objects.filter(user_id=user_id, status__in=ACTIVE_STATUSES)
    pending = rows.count()
    now = timezone.now()
    rows.exclude(status="revoke_pending").update(
        status="revoke_pending",
        version=F("version") + 1,
        revocation_requested_at=now,
        revocation_reason=reason_code[:64],
        updated_at=now,
    )
    # Bounded worker repair materializes work; never enumerate a user's entire
    # participation history while a moderation transaction holds the policy gate.
    return pending


def invalidate_block_pair(blocker_id, blocked_id):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Video invalidation requires an atomic transaction.")
    peers = VideoAdmission.objects.filter(
        session_id=OuterRef("session_id"), user_id=blocked_id, status__in=ACTIVE_STATUSES
    )
    rows = (
        VideoAdmission.objects.filter(user_id=blocker_id, status__in=ACTIVE_STATUSES)
        .annotate(has_peer=Exists(peers))
        .filter(has_peer=True)
    )
    pending = rows.count()
    now = timezone.now()
    rows.exclude(status="revoke_pending").update(
        status="revoke_pending",
        version=F("version") + 1,
        revocation_requested_at=now,
        revocation_reason="member_block",
        updated_at=now,
    )
    return pending


def invalidate_session(session_id, reason_code="session_closed"):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Video invalidation requires an atomic transaction.")
    room = VideoRoom.objects.select_for_update().filter(session_id=session_id).first()
    if room is None or room.status == VideoRoom.Status.CLOSED:
        return 0
    if room.status != VideoRoom.Status.CLOSING:
        room.status = VideoRoom.Status.CLOSING
        room.version += 1
        room.save(update_fields=["status", "version", "updated_at"])
    rows = list(
        VideoAdmission.objects.select_for_update()
        .filter(session_id=session_id, status__in=ACTIVE_STATUSES)
        .order_by("id")
    )
    for row in rows:
        _queue_revoke(row, reason_code)
    _operation(room, VideoOperation.Action.DELETE)
    return len(rows)


@transaction.atomic
def leave_admission(*, actor, admission_id):
    actor = _lock_actor(actor)
    with policy.policy_lock():
        _, admission = _locked_own_admission(actor, admission_id)
        _queue_revoke(admission, "member_leave")
        record_event(actor, "video.admission.leave_requested", admission)
        return admission


def release_audio_registration(admission):
    """Release only this admission's booking, after confirmed Cloud removal.

    The existing append-only audit records the exact registration version at
    Join. A later reservation is another intention and must remain untouched.
    Legacy bindings fall back conservatively to existing event history.
    Caller holds the session/policy/admission locks in its ACK transaction.
    """
    if (
        admission.status != VideoAdmission.Status.REVOKED
        or admission.is_host
        or admission.session.media_mode != "audio"
    ):
        return
    from community_sessions.models import RegistrationEvent, SessionRegistration
    from community_sessions.services import _registration_event
    from core.models import AuditEvent

    if VideoAdmission.objects.filter(
        session_id=admission.session_id,
        user_id=admission.user_id,
        created_at__gt=admission.created_at,
    ).exists():
        return
    registration = (
        SessionRegistration.objects.select_for_update()
        .filter(session_id=admission.session_id, member_id=admission.user_id, status="registered")
        .first()
    )
    if registration is None:
        return
    binding = AuditEvent.objects.filter(
        action="video.audio.registration_bound",
        target_type=admission._meta.label_lower,
        target_id=str(admission.pk),
    ).first()
    if binding is not None:
        joined_version = binding.metadata.get("version")
    else:
        joined_version = (
            RegistrationEvent.objects.filter(
                registration=registration, created_at__lt=admission.created_at
            )
            .order_by("-version")
            .values_list("version", flat=True)
            .first()
        )
        if (
            joined_version is None
            and registration.version == 1
            and registration.created_at <= admission.created_at
        ):
            joined_version = 1
    if type(joined_version) is not int or registration.version != joined_version:
        return
    registration.status = SessionRegistration.Status.CANCELLED
    registration.version += 1
    registration.save(update_fields=["status", "version", "updated_at"])
    _registration_event(registration, admission.user, "cancelled", "registered")


@transaction.atomic
def host_action(*, actor, admission_id, expected_version, action):
    actor = _lock_actor(actor)
    with policy.policy_lock():
        reference = get_object_or_404(
            VideoAdmission.objects.only("session_id", "user_id", "is_host"), pk=admission_id
        )
        session = _locked_session(reference.session_id)
        require_host(actor, session.pk)
        if not reference.is_host:
            from community_sessions.models import SessionRegistration

            list(
                SessionRegistration.objects.select_for_update().filter(
                    session=session, member_id=reference.user_id
                )
            )
        admission = get_object_or_404(VideoAdmission.objects.select_for_update(), pk=admission_id)
        if admission.version != expected_version:
            raise VideoConflict()
        if action == "remove":
            if admission.is_host:
                raise VideoConflict(
                    "Revoke the host assignment or moderator grant to remove a host."
                )
            from community_sessions.services import remove_registration_for_video

            remove_registration_for_video(
                actor=actor,
                session_id=session.pk,
                member_id=admission.user_id,
                reason_code="video_host_removed",
            )
            admission.refresh_from_db()
            _queue_revoke(admission, "host_removed")
        elif action in {"admit", "promote", "demote"}:
            _live(session)
            room = get_object_or_404(VideoRoom.objects.select_for_update(), session=session)
            _room_safe(room)
            target = User.objects.only("id", "role", "is_active", "email_verified_at").get(
                pk=admission.user_id
            )
            _eligibility(target, session, host=admission.is_host)
            if not admission.is_host:
                _block_conflict(target, session.pk, exclude=admission.pk)
            if action == "admit":
                if (
                    admission.status != VideoAdmission.Status.WAITING
                    or not admission.participant_sid
                ):
                    raise VideoConflict("A verified waiting connection is required.")
                admission.desired_speaker = admission.is_host or session.media_mode == "video"
            else:
                if session.media_mode != "audio" or admission.is_host:
                    raise VideoConflict("Speaker controls apply to audio Space members only.")
                if (
                    admission.status != VideoAdmission.Status.ADMITTED
                    or not admission.participant_sid
                ):
                    raise VideoConflict("Wait for confirmed admission before changing the role.")
                desired = action == "promote"
                if admission.is_speaker == desired:
                    return admission
                admission.desired_speaker = desired
            admission.speaker_requested = False
            admission.status = VideoAdmission.Status.ADMIT_PENDING
            admission.version += 1
            admission.save(
                update_fields=[
                    "status",
                    "version",
                    "desired_speaker",
                    "speaker_requested",
                    "updated_at",
                ]
            )
            _operation(room, _enable_action(session), admission=admission)
        else:
            raise VideoConflict("Unsupported video action.")
        record_event(
            actor, f"video.admission.{action}_requested", admission, {"version": admission.version}
        )
        return admission


@transaction.atomic
def request_speaker(*, actor, admission_id, expected_version, requested):
    actor = _lock_actor(actor)
    with policy.policy_lock():
        session, admission = _locked_own_admission(actor, admission_id)
        _eligibility(actor, session, host=admission.is_host)
        _live(session)
        room = get_object_or_404(VideoRoom.objects.select_for_update(), session=session)
        _room_safe(room)
        if not admission.is_host:
            _block_conflict(actor, session.pk, exclude=admission.pk)
        if admission.version != expected_version:
            raise VideoConflict()
        if (
            session.media_mode != "audio"
            or admission.is_host
            or admission.is_speaker
            or admission.status != VideoAdmission.Status.ADMITTED
        ):
            raise VideoConflict("Only an admitted listener can request to speak.")
        if admission.speaker_requested != requested:
            admission.speaker_requested = requested
            admission.version += 1
            admission.save(update_fields=["speaker_requested", "version", "updated_at"])
            record_event(
                actor,
                "video.speaker.requested" if requested else "video.speaker.request_cancelled",
                admission,
                {"version": admission.version},
            )
        return admission


def revoke_cutoff():
    return int(time.time()) + 60
