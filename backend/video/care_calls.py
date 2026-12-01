"""Call signaling for a claimed conversation. No private call enters the community directory."""

import re
from datetime import UTC, timedelta
from hmac import compare_digest
from uuid import UUID

import httpx
from asgiref.sync import async_to_sync
from django.core.exceptions import ImproperlyConfigured
from django.core.exceptions import PermissionDenied as DjangoDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from livekit import api
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from accounts.models import CareAssignment, User
from care_continuity import runtime
from core.crypto import fingerprint_json
from notifications.services import create_notification
from programs.models import ProgramActivity
from staff_dashboard.messaging import _origin

from . import provider
from .exceptions import VideoConflict, VideoUnavailable
from .models import CareCall, CareCallReuseReceipt


def claimed_assignment(actor, conversation, device, authorization, member_id):
    origin = _origin()
    if not origin:
        raise VideoUnavailable()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", device):
        raise PermissionDenied()
    try:
        with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
            answer = client.get(
                f"{origin}/api/v1/messaging/e2ee/conversations/{conversation}",
                headers={"Authorization": authorization, "X-MotherWell-Device-ID": device},
            )
        if answer.status_code in {401, 403, 404}:
            raise PermissionDenied()
        answer.raise_for_status()
        claim = answer.json()
    except (ValueError, httpx.HTTPError):
        raise VideoUnavailable() from None
    if (
        not isinstance(claim, dict)
        or claim.get("state") != "staff_active"
        or claim.get("id") != str(conversation)
        or claim.get("member_id") != str(member_id)
        or not claim.get("assigned_to_id")
        or str(actor.pk) not in (str(member_id), claim["assigned_to_id"])
    ):
        raise PermissionDenied()
    assignment = CareAssignment.objects.filter(
        member_id=member_id,
        staff_id=claim["assigned_to_id"],
        is_active=True,
        member__is_active=True,
        staff__is_active=True,
    ).first()
    if not assignment:
        raise PermissionDenied()
    return assignment


def _uuid(raw):
    try:
        return UUID(str(raw))
    except (TypeError, ValueError):
        raise ValidationError("Invalid call identifier.") from None


def describe(row):
    return {
        "id": str(row.pk),
        "mode": row.mode,
        "starts_at": row.starts_at.isoformat(),
        "ends_at": row.ends_at.isoformat(),
        "scheduled": row.scheduled,
        "creator_id": str(row.creator_id),
    }


def calls_action(actor, conversation, assignment, data=None, request_id=None):
    now = timezone.now()
    rows = CareCall.objects.filter(conversation_id=conversation, assignment=assignment)
    open_rows = rows.filter(ended_at__isnull=True, ends_at__gt=now).order_by("starts_at")
    if data is None:
        return {"calls": [describe(row) for row in open_rows]}
    if not isinstance(data, dict):
        raise ValidationError("Invalid call action.")
    action = data.get("action")
    if action == "create":
        if set(data) - {"action", "mode", "starts_at"} or data.get("mode") not in (
            "audio",
            "video",
        ):
            raise ValidationError("Choose audio or video.")
        scheduled = "starts_at" in data
        if scheduled and actor.pk != assignment.staff_id:
            raise PermissionDenied("Only your care provider can schedule a call.")
        key = _uuid(request_id)
        try:
            starts = parse_datetime(str(data["starts_at"])) if scheduled else now
        except (OverflowError, ValueError):
            starts = None
        if starts is None or timezone.is_naive(starts) or starts.year >= 9999:
            raise ValidationError("Choose a date and time.")
        with transaction.atomic():
            # Request keys are scoped to the creator across all assignments.
            # Lock that account before taking the narrower scheduling lock.
            if (
                not User.objects.select_for_update(no_key=True)
                .filter(pk=actor.pk, is_active=True)
                .exists()
            ):
                raise PermissionDenied()
            if (
                not CareAssignment.objects.select_for_update()
                .filter(pk=assignment.pk, is_active=True)
                .first()
            ):
                raise PermissionDenied()
            replay = CareCall.objects.filter(creator=actor, request_id=key).first()
            if replay:
                if (
                    replay.assignment_id != assignment.pk
                    or replay.conversation_id != conversation
                    or replay.mode != data["mode"]
                    or replay.scheduled != scheduled
                    or (scheduled and replay.starts_at != starts)
                    or replay.ended_at
                    or replay.ends_at <= now
                ):
                    raise VideoConflict()
                return describe(replay)
            request_digest = fingerprint_json(
                [
                    str(assignment.pk),
                    str(conversation),
                    data["mode"],
                    starts.astimezone(UTC).isoformat() if scheduled else None,
                ]
            )
            receipt = (
                CareCallReuseReceipt.objects.select_related("call")
                .filter(creator=actor, request_id=key)
                .first()
            )
            if receipt:
                if (
                    not compare_digest(receipt.request_digest, request_digest)
                    or receipt.call.ended_at
                    or receipt.call.ends_at <= now
                ):
                    raise VideoConflict()
                return describe(receipt.call)
            if scheduled and starts < now:
                raise ValidationError("Choose a future time.")
            ends = starts + timedelta(minutes=30)
            overlap = open_rows.filter(starts_at__lt=ends, ends_at__gt=starts).first()
            if overlap:
                if overlap.mode == data["mode"] and (
                    overlap.starts_at <= now if not scheduled else overlap.starts_at == starts
                ):
                    CareCallReuseReceipt.objects.create(
                        creator=actor,
                        request_id=key,
                        request_digest=request_digest,
                        call=overlap,
                    )
                    return describe(overlap)
                raise VideoConflict("Another call is scheduled for this time.")
            activity = None
            if scheduled:
                activity = ProgramActivity.objects.create(
                    member_id=assignment.member_id,
                    title=f"Care team {data['mode']} call",
                    description="Join from your care team conversation in Messages.",
                    starts_at=starts,
                    ends_at=ends,
                )
            row = CareCall.objects.create(
                assignment=assignment,
                conversation_id=conversation,
                creator=actor,
                request_id=key,
                mode=data["mode"],
                starts_at=starts,
                ends_at=ends,
                scheduled=scheduled,
                activity=activity,
            )
            recipient = (
                assignment.staff_id if actor.pk == assignment.member_id else assignment.member_id
            )
            create_notification(
                recipient_id=recipient,
                source_key=f"care-call:{row.pk}",
                kind="messages",
                target_type="care_call",
                target_id=row.pk,
                expires_at=ends,
            )
            return describe(row)
    if action not in ("join", "notice", "heard", "check", "end") or set(data) != {
        "action",
        "call_id",
    }:
        raise ValidationError("Invalid call action.")
    with transaction.atomic():
        row = rows.select_for_update().filter(pk=_uuid(data["call_id"])).first()
        if row is None:
            raise NotFound()
        if action == "end":
            if row.ended_at is None:
                row.ended_at = now
                row.save(update_fields=["ended_at"])
                if row.activity_id:
                    ProgramActivity.objects.filter(pk=row.activity_id).delete()
            return {"ended": True}
        if row.ended_at or not row.starts_at <= now < row.ends_at:
            raise VideoConflict("This call is not open.")
        field = "member_seen" if actor.pk == assignment.member_id else "provider_seen"
        setattr(row, field, now)
        row.save(update_fields=[field])

    def still_authorized():
        return rows.filter(
            pk=row.pk,
            ended_at__isnull=True,
            ends_at__gt=timezone.now(),
            assignment__is_active=True,
            assignment__member__is_active=True,
            assignment__staff__is_active=True,
        ).exists()

    try:
        result = async_to_sync(runtime.private_media)(
            row.pk, row.mode, actor.pk == assignment.member_id, action, still_authorized
        )
    except DjangoDenied:
        raise PermissionDenied() from None
    except (api.TwirpError, OSError, ImproperlyConfigured):
        raise VideoUnavailable() from None
    if result["state"] == "ended":
        rows.filter(pk=row.pk, ended_at__isnull=True).update(ended_at=now)
        raise VideoConflict("Call ended.")
    return {**describe(row), **result, "active": result["state"] == "ready"}


def close_finished_calls():
    now = timezone.now()
    stale = now - timedelta(seconds=100)
    eligible = CareCall.objects.filter(cleaned_at__isnull=True)
    eligible.filter(ended_at__isnull=True).filter(
        Q(ends_at__lte=now)
        | Q(assignment__is_active=False)
        | Q(assignment__staff__is_active=False)
        | Q(assignment__member__is_active=False)
        | Q(member_seen__lt=stale)
        | Q(provider_seen__lt=stale)
    ).update(ended_at=now)
    for row in eligible.filter(ended_at__isnull=False).order_by("ended_at")[:100]:
        if row.activity_id and row.starts_at > row.ended_at:
            ProgramActivity.objects.filter(pk=row.activity_id).delete()
        if row.member_seen or row.provider_seen:
            try:
                provider.get_provider().delete(row.room_name)
            except (provider.ProviderError, VideoUnavailable):
                continue
        # Previously issued join grants can live for up to 45 seconds.
        if row.ended_at <= now - timedelta(seconds=46):
            CareCall.objects.filter(pk=row.pk).update(cleaned_at=now)
