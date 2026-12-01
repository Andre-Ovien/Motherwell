"""Server-owned recipient selection and current source authorization.

Fanout is database-only and bounded. Inbox access and each push attempt recheck
the source independently; an enqueued update is never a lasting access grant.
"""

import hashlib
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from django.db import connection, transaction
from django.db.models import (
    BooleanField,
    Case,
    Exists,
    F,
    OuterRef,
    Q,
    Subquery,
    UUIDField,
    Value,
    When,
)
from django.utils import timezone

from accounts.models import CareAssignment, User
from community.models import CommunityParticipation, CommunityRestriction
from community_sessions.models import CommunitySession, SessionRegistration, SessionReminder
from core.crypto import decrypt_json
from core.models import OutboxFanout
from core.outbox import DeliveryLeaseExpired, live_claim
from enrollment.models import Enrollment

STAFF_ROLES = {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}
FANOUT_BATCH_SIZE = 100
NOTIFICATION_LIFETIME = timedelta(days=30)


def _users():
    return User.objects.filter(is_active=True, email_verified_at__isnull=False)


def _approved_members():
    return _users().filter(role="member", enrollment__status="approved")


def _session_members():
    suspended = CommunityRestriction.objects.filter(user_id=OuterRef("pk"), is_suspended=True)
    suspended = suspended.filter(
        Q(suspended_until__isnull=True) | Q(suspended_until__gt=timezone.now())
    )
    opted_out = CommunityParticipation.objects.filter(user_id=OuterRef("pk"), is_active=False)
    return _users().filter(role=User.Role.MEMBER).filter(~Exists(suspended), ~Exists(opted_out))


def _moderators():
    return _users().filter(role__in=STAFF_ROLES, community_moderator__is_active=True)


def _care_staff(member_id):
    assignments = CareAssignment.objects.filter(member_id=member_id, is_active=True).values(
        "staff_id"
    )
    return _users().filter(role__in=STAFF_ROLES, pk__in=assignments)


def visible_notifications(user, queryset):
    """Filter a cursor page in SQL, without a source query per notification."""
    from community.models import CommunityPost, CommunityReport
    from crisis.models import Concern
    from messaging.models import Message
    from programs.models import Announcement
    from video.models import CareCall
    from wellness.models import CheckIn

    actor = (
        _users()
        .only("id", "role")
        .filter(pk=getattr(user, "pk", None))
        .annotate(
            approved_member=Exists(_approved_members().filter(pk=OuterRef("pk"))),
            session_member=Exists(_session_members().filter(pk=OuterRef("pk"))),
            moderator=Exists(_moderators().filter(pk=OuterRef("pk"))),
        )
        .first()
    )
    if actor is None:
        return queryset.none()
    now = timezone.now()
    queryset = queryset.filter(recipient_id=actor.pk).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )
    assignments = CareAssignment.objects.filter(staff_id=actor.pk, is_active=True).values(
        "member_id"
    )
    if actor.role == User.Role.MEMBER:
        enrollments = Enrollment.objects.filter(member_id=actor.pk)
        messages = Message.objects.filter(conversation__member_id=actor.pk).exclude(
            sender_id=actor.pk
        )
        checkins = CheckIn.objects.none()
        concerns = Concern.objects.none()
    elif actor.role in STAFF_ROLES:
        enrollments = Enrollment.objects.filter(member_id__in=assignments)
        messages = Message.objects.filter(conversation__member_id__in=assignments).exclude(
            sender_id=actor.pk
        )
        checkins = CheckIn.objects.filter(member_id__in=assignments)
        concerns = Concern.objects.filter(member_id__in=assignments)
    else:
        return queryset.none()

    def target(kind, sources, *, versioned=True):
        sources = sources.filter(pk=OuterRef("target_id"))
        if versioned:
            sources = sources.filter(version=OuterRef("source_version"))
        return Q(target_type=kind) & Q(Exists(sources))

    calls = CareCall.objects.filter(
        assignment__is_active=True, ended_at__isnull=True, ends_at__gt=now
    ).filter(Q(assignment__staff=actor) | Q(assignment__member=actor))
    condition = (
        target("care_call", calls, versioned=False)
        | target("enrollment", enrollments)
        | target("message", messages, versioned=False)
        | target("checkin", checkins)
        | target("concern", concerns)
    )
    if actor.approved_member:
        announcements = Announcement.objects.filter(
            status="published", visible_from__lte=now
        ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        condition |= target("announcement", announcements)
    if actor.session_member:
        registrations = SessionRegistration.objects.filter(member_id=actor.pk)
        sessions = CommunitySession.objects.filter(registrations__member_id=actor.pk).exclude(
            status="draft"
        )
        current_registration = SessionRegistration.objects.filter(
            session_id=OuterRef("session_id"),
            member_id=actor.pk,
            status="registered",
            version=OuterRef("registration_version"),
        )
        reminders = (
            SessionReminder.objects.filter(
                member_id=actor.pk,
                is_cancelled=False,
                queued_at__isnull=False,
                session__status="scheduled",
                session__starts_at__gt=now,
                schedule_version=F("session__version"),
            )
            .alias(current_registration=Exists(current_registration))
            .filter(current_registration=True)
        )
        condition |= (
            target("registration", registrations)
            | target("session", sessions)
            | target("session_reminder", reminders, versioned=False)
        )
    if actor.moderator:
        condition |= (
            target("community_report", CommunityReport.objects.all())
            | target("community_post", CommunityPost.objects.filter(status="visible"))
            | target("session", CommunitySession.objects.filter(hosts__user_id=actor.pk))
        )
    return queryset.filter(condition).annotate(
        call_member_id=Subquery(
            calls.filter(pk=OuterRef("target_id")).values("assignment__member_id")[:1]
        ),
        resolved_target_id=Case(
            When(
                target_type="care_call",
                then=Subquery(calls.filter(pk=OuterRef("target_id")).values("conversation_id")[:1]),
            ),
            When(
                target_type="message",
                then=Subquery(
                    Message.objects.filter(pk=OuterRef("target_id")).values("conversation_id")[:1]
                ),
            ),
            When(
                target_type="session_reminder",
                then=Subquery(
                    SessionReminder.objects.filter(pk=OuterRef("target_id")).values("session_id")[
                        :1
                    ]
                ),
            ),
            When(
                target_type="registration",
                then=Subquery(
                    SessionRegistration.objects.filter(pk=OuterRef("target_id")).values(
                        "session_id"
                    )[:1]
                ),
            ),
            default=F("target_id"),
            output_field=UUIDField(),
        ),
        is_staff_destination=Value(actor.role != User.Role.MEMBER, output_field=BooleanField()),
    )


def source_visible(user, notification):
    from .models import Notification

    return visible_notifications(user, Notification.objects.filter(pk=notification.pk)).exists()


@dataclass(frozen=True)
class Route:
    target_type: str
    target_id: UUID
    source_version: int
    kind: str
    recipients: object
    expires_at: object = None


SUPPORTED_TOPICS = {
    "enrollment.submitted",
    "enrollment.status_changed",
    "messaging.message_created",
    "wellness.checkin_submitted",
    "wellness.review_changed",
    "crisis.concern_created",
    "crisis.concern_updated",
    "crisis.concern_escalated",
    "community.post_created",
    "community.report_created",
    "community.registration_changed",
    "community.session_reminder_due",
    "programs.announcement_published",
} | {
    f"community.session_{action}"
    for action in ("created", "schedule", "update", "start", "complete", "cancel", "expired")
}


def _route(event):
    from community.models import CommunityPost, CommunityReport
    from crisis.models import Concern
    from messaging.models import Message
    from programs.models import Announcement
    from wellness.models import CheckIn

    payload = decrypt_json(event.payload_ciphertext)
    topic = event.topic
    if topic.startswith("enrollment."):
        source = Enrollment.objects.filter(pk=payload["enrollment_id"]).first()
        if source is None or (topic == "enrollment.submitted" and source.status != "submitted"):
            return None
        if payload.get("version", source.version) != source.version:
            return None
        recipients = _users().filter(
            Q(pk=source.member_id, role="member")
            | Q(pk__in=_care_staff(source.member_id).values("pk"))
        )
        return Route("enrollment", source.pk, source.version, "program", recipients)
    if topic == "messaging.message_created":
        source = (
            Message.objects.select_related("sender", "conversation")
            .only("id", "sender_id", "sender__role", "conversation_id", "conversation__member_id")
            .filter(pk=payload["message_id"])
            .first()
        )
        if source is None:
            return None
        recipients = (
            _care_staff(source.conversation.member_id)
            if source.sender.role == "member"
            else _users().filter(pk=source.conversation.member_id, role="member")
        ).exclude(pk=source.sender_id)
        return Route("message", source.pk, 1, "messages", recipients)
    if topic.startswith("wellness."):
        source = (
            CheckIn.objects.only("id", "member_id", "version")
            .filter(pk=payload["check_in_id"])
            .first()
        )
        if source is None or payload.get("version", 1) != source.version:
            return None
        return Route("checkin", source.pk, source.version, "care", _care_staff(source.member_id))
    if topic.startswith("crisis."):
        source = (
            Concern.objects.only("id", "member_id", "version")
            .filter(pk=payload["concern_id"])
            .first()
        )
        if source is None or payload.get("version", source.version) != source.version:
            return None
        return Route("concern", source.pk, source.version, "care", _care_staff(source.member_id))
    if topic in {"community.post_created", "community.report_created"}:
        post = topic == "community.post_created"
        model, key = (CommunityPost, "post_id") if post else (CommunityReport, "report_id")
        source = model.objects.filter(pk=payload[key]).first()
        if source is None or source.version != 1:
            return None
        return Route(
            "community_post" if post else "community_report",
            source.pk,
            source.version,
            "community",
            _moderators(),
        )
    if topic == "programs.announcement_published":
        source = (
            Announcement.objects.filter(
                pk=payload["announcement_id"], status="published", visible_from__lte=timezone.now()
            )
            .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
            .first()
        )
        if source is None or source.version != payload["version"]:
            return None
        return Route(
            "announcement",
            source.pk,
            source.version,
            "program",
            _approved_members(),
            source.expires_at,
        )
    if topic == "community.registration_changed":
        source = SessionRegistration.objects.filter(pk=payload["registration_id"]).first()
        if source is None or source.version != payload["version"]:
            return None
        return Route(
            "registration",
            source.pk,
            source.version,
            "sessions",
            _session_members().filter(pk=source.member_id),
        )
    if topic == "community.session_reminder_due":
        from community_sessions.services import reminder_still_valid

        source = (
            SessionReminder.objects.select_related("session")
            .filter(pk=payload["reminder_id"])
            .first()
        )
        if source is None or not reminder_still_valid(source.pk):
            return None
        return Route(
            "session_reminder",
            source.pk,
            1,
            "sessions",
            _session_members().filter(pk=source.member_id),
            source.session.starts_at,
        )
    if topic.startswith("community.session_"):
        source = CommunitySession.objects.filter(pk=payload["session_id"]).first()
        if source is None or source.version != payload["version"] or source.status == "draft":
            return None
        members = _session_members().filter(
            pk__in=SessionRegistration.objects.filter(session=source, status="registered").values(
                "member_id"
            )
        )
        hosts = _moderators().filter(community_host_roles__session=source)
        recipients = _users().filter(Q(pk__in=members.values("pk")) | Q(pk__in=hosts.values("pk")))
        return Route("session", source.pk, source.version, "sessions", recipients)
    raise ValueError("Unknown notification topic.")


@transaction.atomic
def materialize(event):
    """Return True on completion, False after a committed bounded recipient page."""
    from .models import Notification
    from .services import queue_deliveries

    current = live_claim(event).select_for_update().first()
    if current is None:
        raise DeliveryLeaseExpired()
    route = _route(current)
    if route is None:
        return True
    source_key = f"{current.topic}:{route.target_id}:{route.source_version}"
    # This checkpoint outlives delivered outbox retention. Duplicate sources
    # cannot broadcast historical updates to later accounts or devices.
    source_lock = int.from_bytes(
        hashlib.sha256(source_key.encode()).digest()[:4], "big", signed=True
    )
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s,%s)", [1728053241, source_lock])
    checkpoint, _ = OutboxFanout.objects.get_or_create(
        source_key=source_key, defaults={"event": current}
    )
    checkpoint = OutboxFanout.objects.select_for_update().get(pk=checkpoint.pk)
    if checkpoint.completed_at:
        return True
    # A broadcast has a stable upper audience cutoff; later account creation does
    # not keep a large event alive indefinitely. Recheck actual access at send.
    recipients = route.recipients.filter(created_at__lte=checkpoint.created_at)
    if checkpoint.recipient_cursor:
        recipients = recipients.filter(pk__gt=checkpoint.recipient_cursor)
    ids = list(recipients.order_by("pk").values_list("pk", flat=True)[: FANOUT_BATCH_SIZE + 1])
    page = ids[:FANOUT_BATCH_SIZE]
    expiry = route.expires_at or (current.created_at + NOTIFICATION_LIFETIME)
    if page:
        # Different outbox rows may refer to the same durable business source
        # after outbox retention. Serialize that source, then enqueue only newly
        # created inbox rows; never replay old updates onto newly bound devices.
        existing = set(
            Notification.objects.filter(source_key=source_key, recipient_id__in=page).values_list(
                "recipient_id", flat=True
            )
        )
        new_ids = [recipient_id for recipient_id in page if recipient_id not in existing]
        Notification.objects.bulk_create(
            [
                Notification(
                    recipient_id=recipient_id,
                    source_key=source_key,
                    kind=route.kind,
                    target_type=route.target_type,
                    target_id=route.target_id,
                    source_version=route.source_version,
                    expires_at=expiry,
                )
                for recipient_id in new_ids
            ],
            ignore_conflicts=True,
        )
        notifications = list(
            Notification.objects.filter(source_key=source_key, recipient_id__in=new_ids)
        )
        queue_deliveries(notifications)
        checkpoint.recipient_cursor = page[-1]
    completed = len(ids) <= FANOUT_BATCH_SIZE
    if completed:
        checkpoint.completed_at = timezone.now()
    checkpoint.save(update_fields=["recipient_cursor", "completed_at", "updated_at"])
    return completed
