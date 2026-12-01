import uuid
from datetime import timedelta

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import Case, Exists, IntegerField, OuterRef, Q, Value, When
from django.utils import timezone

from accounts.models import User
from community import policy
from core.audit import record_event

from . import provider, services
from .models import VideoAdmission, VideoOperation, VideoRoom

MAX_ATTEMPTS = 10
LEASE_SECONDS = 90  # Exceeds the worker hard task limit and bounded HTTP transport.
ENABLE_ACTIONS = {VideoOperation.Action.ENABLE, VideoOperation.Action.AUDIO_ENABLE}


def repair_pending_revocations(limit=50):
    """Materialize work for SQL-trigger invalidations without storing secrets in SQL."""
    matching = VideoOperation.objects.filter(
        admission_id=OuterRef("pk"), target_version=OuterRef("version"), action="revoke"
    )
    ids = list(
        VideoAdmission.objects.filter(status="revoke_pending")
        .annotate(has_work=Exists(matching))
        .filter(has_work=False)
        .order_by("revocation_requested_at", "id")
        .values_list("pk", flat=True)[:limit]
    )
    for admission_id in ids:
        with transaction.atomic(), policy.policy_lock():
            admission = (
                VideoAdmission.objects.select_for_update()
                .filter(pk=admission_id, status="revoke_pending")
                .first()
            )
            if admission:
                room = VideoRoom.objects.get(session_id=admission.session_id)
                services._operation(room, VideoOperation.Action.REVOKE, admission=admission)
    deletes = VideoOperation.objects.filter(
        room_id=OuterRef("pk"), target_version=OuterRef("version"), action="delete"
    )
    room_ids = list(
        VideoRoom.objects.filter(status="closing")
        .annotate(has_work=Exists(deletes))
        .filter(has_work=False)
        .order_by("created_at", "id")
        .values_list("pk", flat=True)[:limit]
    )
    for room_id in room_ids:
        with transaction.atomic(), policy.policy_lock():
            room = (
                VideoRoom.objects.select_for_update().filter(pk=room_id, status="closing").first()
            )
            if room:
                services._operation(room, VideoOperation.Action.DELETE)


def _eligible(admission, session):
    if not getattr(settings, "VIDEO_ENABLED", False) or services.waiting_connection_expired(
        admission
    ):
        return False
    try:
        user = User.objects.only("id", "role", "is_active", "email_verified_at").get(
            pk=admission.user_id
        )
        services._eligibility(user, session, host=admission.is_host)
        services._live(session)
        if not admission.is_host:
            services._block_conflict(user, session.pk, exclude=admission.pk)
        return True
    except Exception as error:
        from rest_framework.exceptions import APIException

        if isinstance(error, (APIException, User.DoesNotExist)):
            return False
        raise


def claim_operation():
    from care_continuity.models import SpaceReplay

    now = timezone.now()
    with transaction.atomic(), policy.policy_lock():
        priority = Case(
            When(action="revoke", then=Value(0)),
            When(action="delete", then=Value(1)),
            When(action="provision", then=Value(2)),
            default=Value(3),
            output_field=IntegerField(),
        )
        live = VideoAdmission.objects.filter(session_id=OuterRef("room__session_id")).exclude(
            status="revoked"
        )
        preparing_replay = SpaceReplay.objects.filter(
            session_id=OuterRef("room__session_id"), phase__in=["enabled", "starting"]
        )
        candidates = list(
            VideoOperation.objects.filter(status__in=["pending", "running"], available_at__lte=now)
            .filter(Q(room__locked_until__isnull=True) | Q(room__locked_until__lte=now))
            .annotate(has_live_admissions=Exists(live))
            .filter(~Q(action="delete") | Q(has_live_admissions=False))
            .filter(~Q(action__in=ENABLE_ACTIONS) | ~Exists(preparing_replay))
            .annotate(priority=priority)
            .order_by("priority", "available_at", "id")
            .values_list("pk", "room_id", "room__session_id")[:20]
        )
        for operation_id, room_id, session_id in candidates:
            session = services._session_model().objects.select_for_update().get(pk=session_id)
            room = VideoRoom.objects.select_for_update().get(pk=room_id)
            if room.locked_until and room.locked_until > now:
                continue
            operation = VideoOperation.objects.select_for_update().get(pk=operation_id)
            if operation.attempts >= MAX_ATTEMPTS:
                operation.status = VideoOperation.Status.FAILED
                operation.last_error_code = "attempts_exhausted"
                operation.save(update_fields=["status", "last_error_code", "updated_at"])
                continue
            admission = None
            if operation.admission_id:
                admission = VideoAdmission.objects.select_for_update().get(
                    pk=operation.admission_id
                )
            valid = True
            if operation.action in ENABLE_ACTIONS:
                valid = bool(
                    admission
                    and operation.action == services._enable_action(session)
                    and admission.status == "admit_pending"
                    and admission.version == operation.target_version
                    and admission.participant_sid
                    and room.status == "ready"
                    and _eligible(admission, session)
                    and not VideoAdmission.objects.filter(
                        session=session, status="revoke_pending"
                    ).exists()
                )
                if (
                    not valid
                    and admission
                    and admission.status not in {"revoked", "revoke_pending"}
                ):
                    services._queue_revoke(admission, "eligibility_changed")
            elif operation.action == VideoOperation.Action.REVOKE:
                valid = bool(
                    admission
                    and admission.status == "revoke_pending"
                    and admission.version == operation.target_version
                )
            elif operation.action == VideoOperation.Action.PROVISION:
                valid = (
                    room.status == "pending"
                    and room.room_name == operation.room_name
                    and session.status in {"scheduled", "live"}
                    and session.ends_at > now
                )
            elif operation.action == VideoOperation.Action.DELETE:
                valid = room.status == "closing" and room.room_name == operation.room_name
                if (
                    valid
                    and VideoAdmission.objects.filter(session=session)
                    .exclude(status="revoked")
                    .exists()
                ):
                    continue
            if not valid:
                operation.status = VideoOperation.Status.CANCELLED
                operation.save(update_fields=["status", "updated_at"])
                continue
            lease = uuid.uuid4()
            room.lease_id = lease
            room.locked_until = now + timedelta(seconds=LEASE_SECONDS)
            room.save(update_fields=["lease_id", "locked_until", "updated_at"])
            operation.lease_id = lease
            operation.status = VideoOperation.Status.RUNNING
            operation.attempts += 1
            operation.save(update_fields=["lease_id", "status", "attempts", "updated_at"])
            return operation
    return None


def execute(operation):
    """Only this phase performs network IO; caller must not have an open transaction."""
    if operation.action in {VideoOperation.Action.PROVISION, *ENABLE_ACTIONS}:
        provider.configuration()
    adapter = provider.get_provider()
    if operation.action == VideoOperation.Action.PROVISION:
        from care_continuity.models import SpaceReplay
        from community_sessions.models import SessionHost

        session = (
            services._session_model()
            .objects.only("max_members", "status")
            .get(pk=operation.room.session_id)
        )
        host_count = SessionHost.objects.filter(session=session).count()
        recorder_place = (
            session.status == "scheduled"
            or SpaceReplay.objects.filter(session_id=session.pk).exists()
        )
        return adapter.provision(
            operation.room_name, min(110, session.max_members + host_count) + int(recorder_place)
        )
    if operation.action in ENABLE_ACTIONS:
        admission = VideoAdmission.objects.select_related("session").get(pk=operation.admission_id)
        # A newer decision or eligibility invalidation cannot be promoted by an
        # older claimed operation. A change during IO is fenced again in finish.
        if (
            admission.version != operation.target_version
            or admission.status != "admit_pending"
            or operation.action != services._enable_action(admission.session)
        ):
            raise provider.ProviderError("admission_changed")
        return adapter.enable(
            operation.room_name,
            admission.identity,
            media_mode=admission.session.media_mode,
            is_speaker=admission.desired_speaker,
        )
    if operation.action == VideoOperation.Action.REVOKE:
        admission = VideoAdmission.objects.only("identity").get(pk=operation.admission_id)
        return adapter.revoke(operation.room_name, admission.identity, services.revoke_cutoff())
    if operation.action == VideoOperation.Action.DELETE:
        return adapter.delete(operation.room_name)
    raise RuntimeError("Unsupported provider operation.")


def finish(operation, result=None, error=None):
    now = timezone.now()
    if error is None and operation.action == "provision":
        sid = result.get("sid") if isinstance(result, dict) else None
        if not isinstance(sid, str) or not sid.startswith("RM_") or len(sid) > 128:
            error = provider.ProviderError("provider_invalid_acknowledgment")
    with transaction.atomic(), policy.policy_lock():
        session = (
            services._session_model().objects.select_for_update().get(pk=operation.room.session_id)
        )
        room = VideoRoom.objects.select_for_update().get(pk=operation.room_id)
        current = VideoOperation.objects.select_for_update().get(pk=operation.pk)
        if (
            room.lease_id != operation.lease_id
            or current.lease_id != operation.lease_id
            or current.status != "running"
        ):
            return False
        room.lease_id = None
        room.locked_until = None
        if error is not None:
            current.status = (
                VideoOperation.Status.FAILED
                if current.attempts >= MAX_ATTEMPTS
                else VideoOperation.Status.PENDING
            )
            current.available_at = now + timedelta(seconds=min(3600, 10 * 2**current.attempts))
            current.last_error_code = "provider_unavailable"
            room.last_error_code = "provider_unavailable"
            if operation.action in ENABLE_ACTIONS:
                admission = VideoAdmission.objects.select_for_update().get(
                    pk=operation.admission_id
                )
                if (
                    admission.admitted_at is not None
                    and not admission.desired_speaker
                    and admission.status == "admit_pending"
                ):
                    # A failed demotion must not leave an existing microphone
                    # grant indefinitely live while permission retries fail.
                    services._queue_revoke(admission, "speaker_demotion_unconfirmed")
                    current.status = VideoOperation.Status.CANCELLED
        else:
            current.status = VideoOperation.Status.SUCCEEDED
            current.last_error_code = ""
            room.last_error_code = ""
            if operation.action == "provision":
                if (
                    room.status == "pending"
                    and room.room_name == operation.room_name
                    and session.status in {"scheduled", "live"}
                ):
                    room.provider_sid = str((result or {}).get("sid", ""))[:128]
                    room.status = VideoRoom.Status.READY
                else:
                    room.status = VideoRoom.Status.CLOSING
                    room.version += 1
                    services._operation(room, VideoOperation.Action.DELETE)
            elif operation.admission_id:
                admission = VideoAdmission.objects.select_for_update().get(
                    pk=operation.admission_id
                )
                if operation.action in ENABLE_ACTIONS:
                    acknowledged_sid = str((result or {}).get("sid", ""))
                    if (
                        admission.status == "admit_pending"
                        and operation.action == services._enable_action(session)
                        and admission.version == operation.target_version
                        and acknowledged_sid == admission.participant_sid
                        and provider.permissions_acknowledged(
                            result, session.media_mode, admission.desired_speaker
                        )
                        and _eligible(admission, session)
                        and room.status == "ready"
                    ):
                        admission.status = VideoAdmission.Status.ADMITTED
                        admission.admitted_at = admission.admitted_at or now
                        admission.is_speaker = admission.desired_speaker
                        admission.version += 1
                        admission.save(
                            update_fields=[
                                "status",
                                "admitted_at",
                                "is_speaker",
                                "version",
                                "updated_at",
                            ]
                        )
                    else:
                        services._queue_revoke(admission, "admission_changed")
                elif operation.action == "revoke":
                    # Account triggers can advance the version while IO is in
                    # flight. The same opaque identity has still been revoked.
                    if admission.status == "revoke_pending":
                        admission.status = VideoAdmission.Status.REVOKED
                        admission.revoked_at = admission.revoked_at or now
                        admission.version += 1
                        admission.save(
                            update_fields=["status", "revoked_at", "version", "updated_at"]
                        )
                        services.release_audio_registration(admission)
            elif operation.action == "delete" and room.room_name == operation.room_name:
                room.status = VideoRoom.Status.CLOSED
        room.save(
            update_fields=[
                "lease_id",
                "locked_until",
                "last_error_code",
                "status",
                "provider_sid",
                "version",
                "updated_at",
            ]
        )
        current.save(update_fields=["status", "available_at", "last_error_code", "updated_at"])
        record_event(None, "video.provider.operation_finished", current, {"status": current.status})
        return True


def process_batch(limit=5):
    if not 1 <= limit <= 5:
        raise ValueError("Video provider batch must be between 1 and 5.")
    try:
        repair_pending_revocations()
        processed = 0
        for _ in range(limit):
            operation = claim_operation()
            if operation is None:
                break
            try:
                result = execute(operation)
            except Exception as error:
                finish(operation, error=error)
            else:
                finish(operation, result=result)
            processed += 1
        return processed
    finally:
        close_old_connections()


def reconcile_eligibility(limit=50):
    if not 1 <= limit <= 100:
        raise ValueError("Reconciliation batch must be between 1 and 100.")
    ids = list(
        VideoAdmission.objects.exclude(status__in=["revoked", "revoke_pending"])
        .order_by("updated_at", "id")
        .values_list("pk", flat=True)[:limit]
    )
    for admission_id in ids:
        with transaction.atomic(), policy.policy_lock():
            reference = VideoAdmission.objects.only("session_id").get(pk=admission_id)
            session = (
                services._session_model().objects.select_for_update().get(pk=reference.session_id)
            )
            admission = VideoAdmission.objects.select_for_update().get(pk=admission_id)
            if admission.status in {"revoked", "revoke_pending"}:
                continue
            if not _eligible(admission, session):
                services._queue_revoke(admission, "eligibility_changed")
            else:
                # Rotate the bounded scan; active older rows cannot starve later rows.
                admission.save(update_fields=["updated_at"])
    return len(ids)
