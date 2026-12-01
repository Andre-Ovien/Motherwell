import hmac
from datetime import timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from accounts.models import User
from community.policy import (
    is_moderator,
    policy_lock,
    require_audio_member,
    require_member,
    require_moderator,
)
from core.access import lock_user_eligibility
from core.audit import record_event
from core.crypto import encrypt_json, fingerprint_json
from core.outbox import enqueue

from .exceptions import SessionConflict
from .models import (
    SESSION_TITLE_LENGTH_MESSAGE,
    SESSION_TITLE_LIMIT,
    CommunitySession,
    RegistrationEvent,
    SessionEvent,
    SessionHost,
    SessionRegistration,
    SessionReminder,
)

ACTIVE_STATES = [CommunitySession.Status.SCHEDULED, CommunitySession.Status.LIVE]


def _actor(actor):
    current = get_object_or_404(User.objects.select_for_update(no_key=True), pk=actor.pk)
    if not current.is_active:
        raise PermissionDenied()
    return current


def annotate_sessions(queryset, member_id=None):
    from care_continuity.models import SpaceReplay

    queryset = queryset.annotate(
        audio_replay_enabled=Q(status__in=["draft", "scheduled"])
        | Exists(SpaceReplay.objects.filter(session_id=OuterRef("pk")).exclude(phase="withdrawn")),
        registered_count=Count(
            "registrations", filter=Q(registrations__status=SessionRegistration.Status.REGISTERED)
        ),
    )
    if member_id:
        registrations = SessionRegistration.objects.filter(
            session_id=OuterRef("pk"), member_id=member_id
        )
        queryset = queryset.annotate(
            registration_id=Subquery(registrations.values("pk")[:1]),
            registration_status=Subquery(registrations.values("status")[:1]),
            registration_version=Subquery(registrations.values("version")[:1]),
        )
    return queryset


def _active_member_sessions():
    return CommunitySession.objects.filter(status__in=ACTIVE_STATES, ends_at__gt=timezone.now())


def member_sessions(actor, *, mine=False):
    if mine:
        query = CommunitySession.objects.exclude(status=CommunitySession.Status.DRAFT)
        own = SessionRegistration.objects.filter(session_id=OuterRef("pk"), member=actor)
        query = query.annotate(has_own_registration=Exists(own)).filter(has_own_registration=True)
    else:
        query = _active_member_sessions()
    return annotate_sessions(query, actor.pk)


def member_session_revisions(media_modes):
    """Fingerprint the active directory rows for each already authorized media mode."""
    digests = {mode: sha256() for mode in media_modes}
    rows = (
        _active_member_sessions()
        .filter(media_mode__in=digests)
        .order_by("pk")
        .values_list("media_mode", "pk", "version")
    )
    for mode, session_id, version in rows.iterator():
        digests[mode].update(f"{session_id}:{version}\n".encode("ascii"))
    return {mode: digest.hexdigest() for mode, digest in digests.items()}


def staff_sessions(*, include_hosts=True):
    queryset = annotate_sessions(CommunitySession.objects.all())
    return queryset.prefetch_related("hosts") if include_hosts else queryset


def _session_event(session, actor, action, previous="", *, note="", changes=None):
    SessionEvent.objects.create(
        session=session,
        actor=actor,
        action=action,
        from_status=previous,
        to_status=session.status,
        version=session.version,
        evidence_ciphertext=encrypt_json({"note": note, "changes": changes or {}}),
    )
    record_event(
        actor,
        f"community.session.{action}",
        session,
        {"status": session.status, "version": session.version},
    )
    enqueue(
        f"community.session_{action}",
        {"session_id": str(session.pk), "version": session.version},
        dedupe_key=f"session:{session.pk}:{session.version}",
    )


def _registration_event(registration, actor, action, previous="", *, note=""):
    RegistrationEvent.objects.create(
        registration=registration,
        actor=actor,
        action=action,
        from_status=previous,
        to_status=registration.status,
        version=registration.version,
        note_ciphertext=encrypt_json({"note": note}) if note else "",
    )
    record_event(
        actor,
        f"community.registration.{action}",
        registration,
        {"status": registration.status, "version": registration.version},
    )
    enqueue(
        "community.registration_changed",
        {"registration_id": str(registration.pk), "version": registration.version},
        dedupe_key=f"session-registration:{registration.pk}:{registration.version}",
    )


def _validate_title(title, *, existing_title=None):
    if not isinstance(title, str) or not title.strip():
        raise ValidationError({"title": "Enter a session title."})
    if title != existing_title and len(title.strip()) > SESSION_TITLE_LIMIT:
        raise ValidationError({"title": SESSION_TITLE_LENGTH_MESSAGE})


def _validate_schedule(values, *, existing_title=None):
    _validate_title(values["title"], existing_title=existing_title)
    if not isinstance(values["description"], str) or len(values["description"]) > 4000:
        raise ValidationError({"description": "Use a description of at most 4000 characters."})
    start, end = values["starts_at"], values["ends_at"]
    if (
        timezone.is_naive(start)
        or timezone.is_naive(end)
        or not start < end
        or end - start > timedelta(days=1)
    ):
        raise ValidationError(
            {"ends_at": "Use an aware positive session window of at most 24 hours."}
        )
    if not 1 <= values["max_members"] <= 100:
        raise ValidationError({"max_members": "Capacity must be between 1 and 100."})
    try:
        ZoneInfo(values["display_timezone"])
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise ValidationError({"display_timezone": "Use an IANA time zone."}) from error


def _lock_hosts(host_ids):
    from community.models import CommunityModerator

    if not 1 <= len(host_ids) <= 5 or len(host_ids) != len(set(host_ids)):
        raise ValidationError({"host_ids": "Select 1 to 5 distinct active moderators."})
    for host_id in sorted(host_ids):
        user = lock_user_eligibility(host_id, error_field="host_ids")
        if (
            not user.is_active
            or user.email_verified_at is None
            or user.role not in {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}
        ):
            raise ValidationError({"host_ids": "Select active verified moderators."})
    eligible = set(
        CommunityModerator.objects.select_for_update()
        .filter(user_id__in=host_ids, is_active=True)
        .order_by("user_id")
        .values_list("user_id", flat=True)
    )
    if eligible != set(host_ids):
        raise ValidationError(
            {"host_ids": "Each facilitator needs an active community moderator grant."}
        )


def _overlap(host_ids, start, end, *, exclude=None):
    query = CommunitySession.objects.filter(
        status__in=ACTIVE_STATES, starts_at__lt=end, ends_at__gt=start, hosts__user_id__in=host_ids
    )
    if exclude:
        query = query.exclude(pk=exclude)
    if query.exists():
        raise SessionConflict("A facilitator already has an overlapping scheduled or live session.")


def _set_hosts(session, host_ids):
    SessionHost.objects.filter(session=session).delete()
    SessionHost.objects.bulk_create(
        [
            SessionHost(
                session=session,
                user_id=host_id,
                role=SessionHost.Role.HOST if index == 0 else SessionHost.Role.COHOST,
            )
            for index, host_id in enumerate(host_ids)
        ]
    )


def _replace_reminders(session, registrations=None):
    SessionReminder.objects.filter(session=session, is_cancelled=False).update(is_cancelled=True)
    if session.status != CommunitySession.Status.SCHEDULED or session.starts_at <= timezone.now():
        return
    registrations = (
        registrations
        if registrations is not None
        else list(
            SessionRegistration.objects.filter(
                session=session, status=SessionRegistration.Status.REGISTERED
            ).only("id", "member_id", "version")[:101]
        )
    )
    if len(registrations) > 100:
        raise SessionConflict("Session registration capacity is inconsistent.")
    lead = min(max(int(getattr(settings, "COMMUNITY_REMINDER_LEAD_MINUTES", 30)), 1), 1440)
    due = max(timezone.now(), session.starts_at - timedelta(minutes=lead))
    SessionReminder.objects.bulk_create(
        [
            SessionReminder(
                session=session,
                member_id=row.member_id,
                schedule_version=session.version,
                registration_version=row.version,
                due_at=due,
            )
            for row in registrations
        ]
    )


@transaction.atomic
def create_session(
    *,
    actor,
    submission_id,
    title,
    description,
    starts_at,
    ends_at,
    display_timezone,
    max_members,
    host_ids,
    media_mode=None,
):
    actor = _actor(actor)
    with policy_lock():
        actor = require_moderator(actor)
        values = {
            "title": title,
            "description": description,
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
            "display_timezone": display_timezone,
            "max_members": max_members,
            "host_ids": [str(key) for key in host_ids],
        }
        mode = CommunitySession.MediaMode.AUDIO if media_mode is None else media_mode
        if mode not in CommunitySession.MediaMode.values:
            raise ValidationError({"media_mode": "Choose audio or video."})
        legacy_digest = fingerprint_json(values)
        values["media_mode"] = mode
        digest = fingerprint_json(values)
        existing = CommunitySession.objects.filter(
            creator=actor, submission_id=submission_id
        ).first()
        if existing:
            legacy_retry = (
                media_mode is None
                and existing.media_mode == CommunitySession.MediaMode.VIDEO
                and hmac.compare_digest(existing.payload_digest, legacy_digest)
            )
            if not legacy_retry and not hmac.compare_digest(existing.payload_digest, digest):
                raise SessionConflict("The submission ID was used for a different session.")
            return existing, False
        _validate_schedule({**values, "starts_at": starts_at, "ends_at": ends_at})
        if starts_at <= timezone.now():
            raise ValidationError({"starts_at": "Create a future session."})
        _lock_hosts(host_ids)
        session = CommunitySession.objects.create(
            creator=actor,
            submission_id=submission_id,
            payload_digest=digest,
            title=title.strip(),
            description_ciphertext=encrypt_json({"description": description}),
            starts_at=starts_at,
            ends_at=ends_at,
            display_timezone=display_timezone,
            max_members=max_members,
            media_mode=mode,
        )
        _set_hosts(session, host_ids)
        _session_event(session, actor, "created", changes=values)
        return session, True


@transaction.atomic
def act_on_session(*, actor, session_id, expected_version, action, changes=None, note=""):
    actor = _actor(actor)
    with policy_lock():
        actor = require_moderator(actor)
        session = get_object_or_404(CommunitySession.objects.select_for_update(), pk=session_id)
        if session.version != expected_version:
            raise SessionConflict()
        previous = session.status
        hosts = list(session.hosts.order_by("role", "id").values_list("user_id", flat=True))
        if action == "update":
            if previous not in {CommunitySession.Status.DRAFT, CommunitySession.Status.SCHEDULED}:
                raise SessionConflict("Only draft or scheduled sessions can be rescheduled.")
            if not changes:
                raise ValidationError({"changes": "Scheduling fields are required."})
            if changes.get("media_mode", session.media_mode) != session.media_mode:
                raise ValidationError({"media_mode": "A session's media mode cannot be changed."})
            _validate_schedule(changes, existing_title=session.title)
            if changes["starts_at"] <= timezone.now():
                raise ValidationError({"starts_at": "Schedule a future session."})
            _lock_hosts(changes["host_ids"])
            count = SessionRegistration.objects.filter(
                session=session, status=SessionRegistration.Status.REGISTERED
            ).count()
            if changes["max_members"] < count:
                raise SessionConflict("Capacity cannot be reduced below confirmed registrations.")
            if previous == CommunitySession.Status.SCHEDULED:
                _overlap(
                    changes["host_ids"],
                    changes["starts_at"],
                    changes["ends_at"],
                    exclude=session.pk,
                )
            for field in ("title", "starts_at", "ends_at", "display_timezone", "max_members"):
                setattr(session, field, changes[field])
            session.title = session.title.strip()
            session.description_ciphertext = encrypt_json({"description": changes["description"]})
            _set_hosts(session, changes["host_ids"])
            from video.services import invalidate_session

            invalidate_session(session.pk, "session_rescheduled")
        elif action == "schedule":
            if previous != CommunitySession.Status.DRAFT or session.starts_at <= timezone.now():
                raise SessionConflict("Only a future draft can be scheduled.")
            _validate_title(session.title)
            _lock_hosts(hosts)
            _overlap(hosts, session.starts_at, session.ends_at, exclude=session.pk)
            session.status = CommunitySession.Status.SCHEDULED
        elif action == "start":
            if (
                previous != CommunitySession.Status.SCHEDULED
                or not session.starts_at <= timezone.now() < session.ends_at
            ):
                raise SessionConflict(
                    "The scheduled session can only start inside its time window."
                )
            if actor.pk not in hosts:
                raise PermissionDenied("An assigned facilitator must start this session.")
            from care_continuity.replays import prepare_group_replay

            prepare_group_replay(session)
            if session.media_mode == CommunitySession.MediaMode.VIDEO and settings.VIDEO_ENABLED:
                from video.services import provision_room

                provision_room(actor=actor, session_id=session.pk)
            session.status = CommunitySession.Status.LIVE
        elif action in {"complete", "cancel"}:
            if previous in {CommunitySession.Status.COMPLETED, CommunitySession.Status.CANCELLED}:
                raise SessionConflict("The session has already ended.")
            if action == "complete" and (
                previous != CommunitySession.Status.LIVE or actor.pk not in hosts
            ):
                raise PermissionDenied("An assigned facilitator must complete a live session.")
            if action == "cancel" and not note.strip():
                raise ValidationError({"note": "Document the cancellation."})
            session.status = (
                CommunitySession.Status.COMPLETED
                if action == "complete"
                else CommunitySession.Status.CANCELLED
            )
            from video.services import invalidate_session

            invalidate_session(session.pk, "session_ended")
            if action == "cancel":
                for registration in SessionRegistration.objects.filter(
                    session=session, status=SessionRegistration.Status.REGISTERED
                ).order_by("pk"):
                    registration.status = SessionRegistration.Status.CANCELLED
                    registration.version += 1
                    registration.save(update_fields=["status", "version", "updated_at"])
                    _registration_event(
                        registration,
                        actor,
                        "session_cancelled",
                        SessionRegistration.Status.REGISTERED,
                    )
        else:
            raise ValidationError({"action": "Unsupported session action."})
        session.version += 1
        session.save()
        _replace_reminders(session)
        snapshot = None
        if changes:
            snapshot = {
                **changes,
                "starts_at": changes["starts_at"].isoformat(),
                "ends_at": changes["ends_at"].isoformat(),
                "host_ids": [str(key) for key in changes["host_ids"]],
            }
        _session_event(session, actor, action, previous, note=note, changes=snapshot)
        return session


@transaction.atomic
def registration_action(*, actor, session_id, expected_version, action):
    actor = _actor(actor)
    with policy_lock():
        session = get_object_or_404(
            CommunitySession.objects.select_for_update().exclude(
                status=CommunitySession.Status.DRAFT
            ),
            pk=session_id,
        )
        actor = (
            require_audio_member(actor)
            if session.media_mode == CommunitySession.MediaMode.AUDIO
            else require_member(actor)
        )
        row = (
            SessionRegistration.objects.select_for_update()
            .filter(session=session, member=actor)
            .first()
        )
        if row and row.status == SessionRegistration.Status.REMOVED:
            raise PermissionDenied("A moderator must reinstate access before registration.")
        if row and (
            (action == "register" and row.status == SessionRegistration.Status.REGISTERED)
            or (action == "cancel" and row.status == SessionRegistration.Status.CANCELLED)
        ):
            return row
        if (row.version if row else 0) != expected_version:
            raise SessionConflict()
        if action == "register":
            if session.status not in ACTIVE_STATES or timezone.now() >= session.ends_at:
                raise SessionConflict("This session is not accepting registrations.")
            if row and row.status == SessionRegistration.Status.REGISTERED:
                return row
            if (
                SessionRegistration.objects.filter(
                    session=session, status=SessionRegistration.Status.REGISTERED
                ).count()
                >= session.max_members
            ):
                raise SessionConflict("The session has no remaining places.")
            if row is None:
                row = SessionRegistration.objects.create(session=session, member=actor)
                previous = ""
            else:
                previous = row.status
                row.status = SessionRegistration.Status.REGISTERED
                row.version += 1
                row.save(update_fields=["status", "version", "updated_at"])
            _registration_event(row, actor, "registered", previous)
            # Replace this member's reminders without cancelling other members.
            SessionReminder.objects.filter(
                session=session, member=actor, is_cancelled=False
            ).update(is_cancelled=True)
            if (
                session.status == CommunitySession.Status.SCHEDULED
                and session.starts_at > timezone.now()
            ):
                lead = min(
                    max(int(getattr(settings, "COMMUNITY_REMINDER_LEAD_MINUTES", 30)), 1), 1440
                )
                SessionReminder.objects.create(
                    session=session,
                    member=actor,
                    schedule_version=session.version,
                    registration_version=row.version,
                    due_at=max(timezone.now(), session.starts_at - timedelta(minutes=lead)),
                )
        elif action == "cancel":
            if row is None:
                raise NotFound()
            if row.status == SessionRegistration.Status.CANCELLED:
                return row
            previous = row.status
            row.status = SessionRegistration.Status.CANCELLED
            row.version += 1
            row.save(update_fields=["status", "version", "updated_at"])
            SessionReminder.objects.filter(
                session=session, member=actor, is_cancelled=False
            ).update(is_cancelled=True)
            from video.services import invalidate_participant

            invalidate_participant(session.pk, actor.pk, "registration_cancelled")
            _registration_event(row, actor, "cancelled", previous)
        else:
            raise ValidationError({"action": "Unsupported registration action."})
        return row


@transaction.atomic
def moderate_registration(*, actor, session_id, registration_id, expected_version, action, note):
    actor = _actor(actor)
    with policy_lock():
        actor = require_moderator(actor)
        session = get_object_or_404(CommunitySession.objects.select_for_update(), pk=session_id)
        row = get_object_or_404(
            SessionRegistration.objects.select_for_update(), pk=registration_id, session=session
        )
        if row.version != expected_version:
            raise SessionConflict()
        if not note.strip():
            raise ValidationError({"note": "Document the moderation action."})
        previous = row.status
        if action == "remove":
            if previous == SessionRegistration.Status.REMOVED:
                raise SessionConflict("The member is already removed.")
            row.status = SessionRegistration.Status.REMOVED
            from video.services import invalidate_participant

            invalidate_participant(session.pk, row.member_id, "participant_removed")
            SessionReminder.objects.filter(
                session=session, member_id=row.member_id, is_cancelled=False
            ).update(is_cancelled=True)
        elif action == "reinstate":
            if previous != SessionRegistration.Status.REMOVED:
                raise SessionConflict("Only a removed registration can be reinstated.")
            row.status = SessionRegistration.Status.CANCELLED
        else:
            raise ValidationError({"action": "Unsupported moderation action."})
        row.version += 1
        row.save(update_fields=["status", "version", "updated_at"])
        _registration_event(row, actor, action, previous, note=note)
        return row


def can_report_session(actor, session_id):
    if is_moderator(actor):
        return CommunitySession.objects.filter(pk=session_id).exists()
    return SessionRegistration.objects.filter(session_id=session_id, member=actor).exists()


@transaction.atomic
def remove_registration_for_video(*, actor, session_id, member_id, reason_code):
    """Host removal preserves the registration ban/history; caller revokes media."""
    actor = _actor(actor)
    with policy_lock():
        actor = require_moderator(actor)
        session = get_object_or_404(CommunitySession.objects.select_for_update(), pk=session_id)
        if not SessionHost.objects.filter(session=session, user=actor).exists():
            raise PermissionDenied("An assigned facilitator must remove participants.")
        row = get_object_or_404(
            SessionRegistration.objects.select_for_update(), session=session, member_id=member_id
        )
        if row.status == SessionRegistration.Status.REMOVED:
            return row
        previous = row.status
        row.status = SessionRegistration.Status.REMOVED
        row.version += 1
        row.save(update_fields=["status", "version", "updated_at"])
        SessionReminder.objects.filter(
            session=session, member_id=member_id, is_cancelled=False
        ).update(is_cancelled=True)
        _registration_event(row, actor, "remove", previous, note=reason_code)
        return row


def is_session_host(actor, session_id):
    return (
        is_moderator(actor)
        and SessionHost.objects.filter(session_id=session_id, user=actor).exists()
    )


@transaction.atomic
def expire_due_sessions(limit=25):
    if not 1 <= limit <= 50:
        raise ValueError("Expiry batch size must be 1 to 50.")
    with policy_lock():
        rows = list(
            CommunitySession.objects.select_for_update(skip_locked=True)
            .filter(status__in=ACTIVE_STATES, ends_at__lte=timezone.now())
            .order_by("ends_at", "id")[:limit]
        )
        for session in rows:
            previous = session.status
            session.status = CommunitySession.Status.COMPLETED
            session.version += 1
            session.save(update_fields=["status", "version", "updated_at"])
            _replace_reminders(session, [])
            from video.services import invalidate_session

            invalidate_session(session.pk, "session_expired")
            _session_event(session, None, "expired", previous)
        return len(rows)


@transaction.atomic
def enqueue_due_reminders(limit=50):
    if not 1 <= limit <= 100:
        raise ValueError("Reminder batch size must be 1 to 100.")
    with policy_lock():
        now = timezone.now()
        current_registration = SessionRegistration.objects.filter(
            session_id=OuterRef("session_id"),
            member_id=OuterRef("member_id"),
            status=SessionRegistration.Status.REGISTERED,
            version=OuterRef("registration_version"),
        )
        rows = list(
            SessionReminder.objects.select_for_update(of=("self",), skip_locked=True)
            .select_related("session")
            .annotate(registration_is_current=Exists(current_registration))
            .filter(is_cancelled=False, queued_at__isnull=True, due_at__lte=now)
            .order_by("due_at", "id")[:limit]
        )
        for reminder in rows:
            valid = (
                reminder.session.status == CommunitySession.Status.SCHEDULED
                and reminder.session.version == reminder.schedule_version
                and reminder.session.starts_at > now
                and reminder.registration_is_current
            )
            if valid:
                enqueue(
                    "community.session_reminder_due",
                    {"reminder_id": str(reminder.pk)},
                    dedupe_key=f"session-reminder:{reminder.pk}",
                )
                reminder.queued_at = now
            else:
                reminder.is_cancelled = True
            reminder.save(update_fields=["queued_at", "is_cancelled", "updated_at"])
        return len(rows)


def reminder_still_valid(reminder_id):
    """A delivery adapter must recheck generation/eligibility before sending."""
    reminder = (
        SessionReminder.objects.select_related("session")
        .filter(pk=reminder_id, is_cancelled=False, queued_at__isnull=False)
        .first()
    )
    if reminder is None:
        return False
    session = reminder.session
    if (
        session.status != CommunitySession.Status.SCHEDULED
        or session.version != reminder.schedule_version
        or session.starts_at <= timezone.now()
    ):
        return False
    if not SessionRegistration.objects.filter(
        session=session,
        member_id=reminder.member_id,
        status=SessionRegistration.Status.REGISTERED,
        version=reminder.registration_version,
    ).exists():
        return False
    try:
        if session.media_mode == CommunitySession.MediaMode.AUDIO:
            require_audio_member(User(pk=reminder.member_id))
        else:
            require_member(User(pk=reminder.member_id))
    except PermissionDenied:
        return False
    return True
