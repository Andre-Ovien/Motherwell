from datetime import UTC, datetime, timedelta
from io import BytesIO

import jwt
from django.db import transaction
from django.utils import timezone
from livekit import api
from rest_framework.exceptions import AuthenticationFailed, ValidationError

from community import policy
from core.audit import record_event
from core.crypto import fingerprint_json
from core.parsers import BoundedObjectJSONParser

from . import provider, services
from .exceptions import VideoConflict
from .models import VideoAdmission, VideoRoom, VideoWebhookEvent


def verify_webhook(raw, authorization):
    _, key, secret = provider.configuration(require_enabled=False)
    if len(raw) > 64 * 1024 or len(authorization) > 8192:
        raise AuthenticationFailed("Invalid video webhook.")
    pieces = authorization.split()
    token = pieces[1] if len(pieces) == 2 and pieces[0].lower() == "bearer" else authorization
    try:
        jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer=key,
            leeway=5,
            options={"require": ["exp", "nbf", "iss"]},
        )
        receiver = api.WebhookReceiver(api.TokenVerifier(key, secret, leeway=timedelta(seconds=5)))
        receiver.receive(raw.decode("utf-8"), token)
    except Exception:
        raise AuthenticationFailed("Invalid video webhook.") from None
    data = BoundedObjectJSONParser().parse(BytesIO(raw))
    event_id, event_type = data.get("id"), data.get("event")
    if not isinstance(event_id, str) or not 8 <= len(event_id) <= 128 or not event_id.isascii():
        raise ValidationError("Invalid provider event identifier.")
    if not isinstance(event_type, str) or not 1 <= len(event_type) <= 64:
        raise ValidationError("Invalid provider event type.")
    try:
        created = int(data.get("createdAt", data.get("created_at", 0)))
        event_at = datetime.fromtimestamp(created, tz=UTC)
        if created <= 0 or event_at > timezone.now() + timedelta(seconds=60):
            raise ValueError()
    except (ValueError, TypeError, OverflowError, OSError):
        raise ValidationError("Invalid provider event time.") from None
    return data, event_at


def _safe_value(data, key, limit=128):
    value = data.get(key, "") if isinstance(data, dict) else ""
    return value if isinstance(value, str) and len(value) <= limit else ""


def _is_replay_recorder(session, room, participant):
    from django.conf import settings

    from care_continuity.models import LocalCapture, SpaceReplay

    if not isinstance(participant, dict):
        return False
    replay = SpaceReplay.objects.filter(session_id=session.pk, room=room).first()
    if replay is None:
        return False
    if settings.MOTHERWELL_LOCAL_RECORDING and getattr(settings, "LOCAL_DEVELOPMENT", False):
        capture = (
            LocalCapture.objects.filter(room=room, object_key=replay.object_key).only("id").first()
        )
        return bool(capture and participant.get("identity") == f"rec_{capture.pk.hex}")
    # Participant kind is assigned by LiveKit and arrives in a signed webhook.
    return participant.get("kind") in ("EGRESS", api.ParticipantInfo.EGRESS)


@transaction.atomic
def apply_webhook(data, event_at):
    with policy.policy_lock():
        digest = fingerprint_json(data)
        existing = VideoWebhookEvent.objects.filter(provider_event_id=data["id"]).first()
        if existing:
            if existing.body_digest != digest:
                raise VideoConflict(
                    "The provider event identifier was reused with different content."
                )
            return existing, False
        event = VideoWebhookEvent.objects.create(
            provider_event_id=data["id"],
            body_digest=digest,
            event_type=data["event"],
            event_at=event_at,
        )
        room_data = data.get("room")
        name = _safe_value(room_data, "name", 64)
        room_sid = _safe_value(room_data, "sid")
        reference = VideoRoom.objects.only("id", "session_id").filter(room_name=name).first()
        if reference is None:
            event.reason_code = "unknown_room"
        else:
            session = (
                services._session_model().objects.select_for_update().get(pk=reference.session_id)
            )
            room = VideoRoom.objects.select_for_update().get(pk=reference.pk)
            if (
                event.event_type == "room_started"
                and room.status == VideoRoom.Status.PENDING
                and not room.provider_sid
                and room_sid
            ):
                # CreateRoom can emit this callback before its response
                # returns to the provisioning worker. Only the response
                # binds the provider SID.
                event.reason_code = "room_start_pending_provision"
            elif room.provider_sid != room_sid or not room_sid:
                services.invalidate_session(session.pk, "provider_room_identity_changed")
                event.reason_code = "room_sid_mismatch"
            elif event.event_type == "room_finished":
                services.invalidate_session(session.pk, "provider_room_finished")
                event.applied = True
            elif event.event_type in {
                "participant_joined",
                "participant_left",
                "participant_connection_aborted",
            }:
                participant = data.get("participant")
                identity = _safe_value(participant, "identity", 64)
                sid = _safe_value(participant, "sid")
                admission = (
                    VideoAdmission.objects.select_for_update()
                    .filter(room_name=name, identity=identity, session=session)
                    .first()
                )
                if admission is None and _is_replay_recorder(session, name, participant):
                    event.reason_code = "space_replay_recorder"
                elif admission is None:
                    # This backend never issues untracked identities. Close the
                    # room rather than authorize an unexpected participant.
                    services.invalidate_session(session.pk, "untracked_participant")
                    event.reason_code = "untracked_participant"
                elif admission.status == "revoked":
                    if event.event_type == "participant_joined":
                        admission.status = VideoAdmission.Status.REVOKE_PENDING
                        admission.version += 1
                        admission.revocation_requested_at = timezone.now()
                        admission.revocation_reason = "provider_revoked_rejoin"
                        admission.last_event_at = event_at
                        admission.save(
                            update_fields=[
                                "status",
                                "version",
                                "revocation_requested_at",
                                "revocation_reason",
                                "last_event_at",
                                "updated_at",
                            ]
                        )
                        services._operation(room, "revoke", admission=admission)
                        event.applied = True
                        event.reason_code = "revoked_rejoin_enforcement"
                    else:
                        event.reason_code = "revoked_admission"
                elif admission.last_event_at and event_at < admission.last_event_at:
                    event.reason_code = "stale_event"
                elif event.event_type in {"participant_left", "participant_connection_aborted"}:
                    if admission.participant_sid and admission.participant_sid != sid:
                        event.reason_code = "stale_participant_sid"
                    else:
                        reason = (
                            "provider_connection_aborted"
                            if event.event_type == "participant_connection_aborted"
                            else "provider_participant_left"
                        )
                        services._queue_revoke(admission, reason)
                        event.applied = True
                elif admission.status == "revoke_pending":
                    services._queue_revoke(
                        admission, admission.revocation_reason or "revocation_pending"
                    )
                    event.reason_code = "revocation_pending"
                elif (
                    not sid
                    or not admission.credential_issued_at
                    or not admission.credential_expires_at
                ):
                    services._queue_revoke(admission, "unissued_connection")
                    event.reason_code = "unissued_connection"
                elif (
                    event_at > admission.credential_expires_at
                    or event_at < admission.credential_issued_at - timedelta(seconds=5)
                ):
                    services._queue_revoke(admission, "credential_time_mismatch")
                    event.reason_code = "credential_time_mismatch"
                elif admission.participant_sid and admission.participant_sid != sid:
                    services._queue_revoke(admission, "connection_changed")
                    event.reason_code = "connection_changed"
                else:
                    from .operations import _eligible

                    if not _eligible(admission, session) or room.status != "ready":
                        services._queue_revoke(admission, "eligibility_changed")
                        event.reason_code = "eligibility_changed"
                    else:
                        if not admission.participant_sid:
                            admission.participant_sid = sid
                            admission.connected_at = event_at
                            admission.last_event_at = event_at
                            admission.version += 1
                            admission.save(
                                update_fields=[
                                    "participant_sid",
                                    "connected_at",
                                    "last_event_at",
                                    "version",
                                    "updated_at",
                                ]
                            )
                        if (
                            session.media_mode == "audio"
                            and not admission.is_host
                            and admission.status == "waiting"
                        ):
                            # Explicit Join reserved this listener. Only the
                            # genuine signed SID and current eligibility may
                            # queue subscribe-only access; the worker must ACK.
                            admission.desired_speaker = False
                            admission.status = VideoAdmission.Status.ADMIT_PENDING
                            admission.version += 1
                            admission.save(
                                update_fields=["desired_speaker", "status", "version", "updated_at"]
                            )
                            services._operation(
                                room, services._enable_action(session), admission=admission
                            )
                        event.applied = True
            else:
                event.reason_code = "unsupported_event"
        event.save(update_fields=["applied", "reason_code", "updated_at"])
        record_event(None, "video.webhook.processed", event, {"event_id": event.provider_event_id})
        return event, True
