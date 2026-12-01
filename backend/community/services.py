import hashlib
import hmac

from django.db import transaction
from django.db.models import CharField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import User
from core.access import lock_user_eligibility
from core.audit import record_event
from core.crypto import decrypt_json, encrypt_json, fingerprint_json
from core.outbox import enqueue

from .exceptions import CommunityConflict
from .models import (
    CommunityBlock,
    CommunityComment,
    CommunityEvent,
    CommunityModerator,
    CommunityParticipation,
    CommunityPost,
    CommunityProfile,
    CommunityReport,
    CommunityRestriction,
    GuidelineAcceptance,
    Guidelines,
)
from .policy import STAFF_ROLES, blocked_member_ids, policy_lock, require_member, require_moderator


def _lock_actor(actor):
    return get_object_or_404(User.objects.select_for_update(no_key=True), pk=actor.pk)


def _text(value, maximum, field="note"):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValidationError({field: f"Provide nonblank text of at most {maximum} characters."})


def _event(actor, action, obj, note="", *, evidence=None):
    CommunityEvent.objects.create(
        actor=actor,
        action=action,
        target_type=obj._meta.model_name,
        target_id=obj.pk,
        version=obj.version,
        note_ciphertext=encrypt_json({"note": note, **(evidence or {})}) if note else "",
    )
    record_event(actor, f"community.{action}", obj, {"version": obj.version})


def _alias(queryset):
    return queryset.annotate(
        author_display_name=Coalesce(
            Subquery(
                CommunityProfile.objects.filter(user_id=OuterRef("author_id")).values(
                    "display_name"
                )[:1]
            ),
            Value("Member"),
            output_field=CharField(),
        )
    )


def visible_posts(actor):
    return _alias(
        CommunityPost.objects.filter(status=CommunityPost.Status.VISIBLE).exclude(
            author_id__in=blocked_member_ids(actor)
        )
    )


def visible_comments(actor, post_id):
    get_object_or_404(visible_posts(actor).only("id"), pk=post_id)
    return _alias(
        CommunityComment.objects.filter(
            post_id=post_id, status=CommunityPost.Status.VISIBLE
        ).exclude(author_id__in=blocked_member_ids(actor))
    )


def moderator_posts():
    return _alias(CommunityPost.objects.all())


def moderator_comments():
    return _alias(CommunityComment.objects.all())


def _ensure_profile(actor):
    return CommunityProfile.objects.get_or_create(
        user=actor, defaults={"display_name": CommunityProfile.default_display_name(actor.pk)}
    )[0]


def owned_blocks(actor):
    return CommunityBlock.objects.filter(blocker=actor).annotate(
        blocked_display_name=Subquery(
            CommunityProfile.objects.filter(user_id=OuterRef("blocked_id")).values("display_name")[
                :1
            ]
        )
    )


def _known_community_member(user_id):
    from enrollment.models import Enrollment

    return (
        CommunityProfile.objects.filter(user_id=user_id).exists()
        or Enrollment.objects.filter(member_id=user_id, approved_at__isnull=False).exists()
    )


@transaction.atomic
def update_profile(*, actor, expected_version, display_name):
    actor = _lock_actor(actor)
    with policy_lock():
        require_member(actor, require_participation=False)
        profile = CommunityProfile.objects.select_for_update().filter(user=actor).first()
        if profile is None:
            if expected_version != 0:
                raise CommunityConflict()
            profile = CommunityProfile.objects.create(user=actor, display_name=display_name)
        else:
            if expected_version != profile.version:
                raise CommunityConflict()
            profile.display_name = display_name
            profile.version += 1
            profile.save(update_fields=["display_name", "version", "updated_at"])
        _event(actor, "profile_changed", profile)
        return profile


@transaction.atomic
def publish_guidelines(*, actor, version, title, content):
    actor = _lock_actor(actor)
    with policy_lock():
        require_moderator(actor)
        if (
            not 1 <= version <= 2**31 - 1
            or not content.strip()
            or len(content.encode()) > 48 * 1024
            or not 1 <= len(title.strip()) <= 200
        ):
            raise ValidationError("Invalid guidelines definition.")
        if Guidelines.objects.filter(version__gte=version).exists():
            raise CommunityConflict("Publish a higher guidelines revision.")
        Guidelines.objects.filter(is_current=True).update(is_current=False)
        row = Guidelines.objects.create(
            version=version,
            title=title,
            content=content,
            content_sha256=hashlib.sha256(content.encode()).hexdigest(),
            published_at=timezone.now(),
            published_by=actor,
        )
        record_event(actor, "community.guidelines_published", row, {"version": row.version})
        return row


@transaction.atomic
def accept_guidelines(*, actor, guidelines_id):
    actor = _lock_actor(actor)
    with policy_lock():
        require_member(actor, require_participation=False)
        guidelines = get_object_or_404(Guidelines, pk=guidelines_id, is_current=True)
        receipt, created = GuidelineAcceptance.objects.get_or_create(
            member=actor,
            guidelines=guidelines,
            defaults={
                "content_sha256": guidelines.content_sha256,
                "accepted_at": timezone.now(),
            },
        )
        if created:
            record_event(
                actor,
                "community.guidelines_accepted",
                receipt,
                {"document_version": guidelines.version},
            )
        return receipt, created


def participation_state(actor):
    from video.models import VideoAdmission

    row = CommunityParticipation.objects.filter(user=actor).first()
    return {
        "is_joined": row.is_active if row else True,
        "version": row.version if row else 0,
        "updated_at": row.updated_at if row else None,
        "video_enforcement_pending": VideoAdmission.objects.filter(
            user=actor, status="revoke_pending"
        ).exists(),
    }


def _leave_feedback(*, is_joined, reason_code, reason_details):
    if reason_code is None and reason_details is None:
        return "", None
    if is_joined:
        raise ValidationError({"reason_code": "Feedback can be submitted when leaving Community."})
    if reason_code not in CommunityParticipation.LeaveReason.values:
        raise ValidationError({"reason_code": "Choose a reason for leaving Community."})
    reason = CommunityParticipation.LeaveReason(reason_code)
    evidence = {"reason_code": reason.value}
    if reason == CommunityParticipation.LeaveReason.OTHER:
        details = reason_details.strip() if isinstance(reason_details, str) else None
        _text(details, 500, "reason_details")
        evidence["reason_details"] = details
        return f"{reason.label}\n{details}", evidence
    if reason_details is not None:
        raise ValidationError(
            {"reason_details": "Enter a written reason only when choosing Other."}
        )
    return reason.label, evidence


@transaction.atomic
def change_participation(
    *, actor, expected_version, is_joined, reason_code=None, reason_details=None
):
    actor = _lock_actor(actor)
    with policy_lock():
        require_member(actor, require_participation=False)
        note, evidence = _leave_feedback(
            is_joined=is_joined, reason_code=reason_code, reason_details=reason_details
        )
        row = CommunityParticipation.objects.select_for_update().filter(user=actor).first()
        if expected_version != (row.version if row else 0):
            raise CommunityConflict()
        changed = row is None or row.is_active != is_joined
        if row is None:
            row = CommunityParticipation.objects.create(user=actor, is_active=is_joined)
        elif changed:
            row.is_active = is_joined
            row.version += 1
            row.save(update_fields=["is_active", "version", "updated_at"])
        if not is_joined:
            from video.services import invalidate_community_user

            invalidate_community_user(actor.pk, "community_left")
        if changed:
            _event(
                actor,
                "community_joined" if is_joined else "community_left",
                row,
                note,
                evidence=evidence,
            )
        return participation_state(actor)


@transaction.atomic
def create_post(*, actor, submission_id, body):
    _text(body, 8000, "body")
    actor = _lock_actor(actor)
    with policy_lock():
        require_member(actor)
        digest = fingerprint_json({"body": body})
        existing = CommunityPost.objects.filter(author=actor, submission_id=submission_id).first()
        if existing:
            if not hmac.compare_digest(existing.payload_digest, digest):
                raise CommunityConflict("The submission identifier was used for different content.")
            if existing.status != CommunityPost.Status.VISIBLE:
                raise CommunityConflict("The original post is no longer available.")
            return visible_posts(actor).get(pk=existing.pk), False
        _ensure_profile(actor)
        post = CommunityPost.objects.create(
            author=actor,
            submission_id=submission_id,
            payload_digest=digest,
            body_ciphertext=encrypt_json({"body": body}),
        )
        _event(actor, "post_created", post)
        enqueue(
            "community.post_created",
            {"post_id": str(post.pk)},
            dedupe_key=f"community-post:{post.pk}",
        )
        return visible_posts(actor).get(pk=post.pk), True


@transaction.atomic
def create_comment(*, actor, post_id, submission_id, body):
    _text(body, 4000, "body")
    actor = _lock_actor(actor)
    with policy_lock():
        require_member(actor)
        get_object_or_404(
            visible_posts(actor).select_for_update(of=("self",)).only("id"), pk=post_id
        )
        digest = fingerprint_json({"post_id": str(post_id), "body": body})
        existing = CommunityComment.objects.filter(
            author=actor, submission_id=submission_id
        ).first()
        if existing:
            if not hmac.compare_digest(existing.payload_digest, digest):
                raise CommunityConflict("The submission identifier was used for different content.")
            if existing.status != CommunityPost.Status.VISIBLE:
                raise CommunityConflict("The original comment is no longer available.")
            return visible_comments(actor, post_id).get(pk=existing.pk), False
        _ensure_profile(actor)
        comment = CommunityComment.objects.create(
            post_id=post_id,
            author=actor,
            submission_id=submission_id,
            payload_digest=digest,
            body_ciphertext=encrypt_json({"body": body}),
        )
        _event(actor, "comment_created", comment)
        return visible_comments(actor, post_id).get(pk=comment.pk), True


@transaction.atomic
def change_block(*, actor, blocked_id, expected_version, is_active):
    actor = _lock_actor(actor)
    with policy_lock():
        require_member(actor)
        if blocked_id == actor.pk:
            raise ValidationError({"blocked_id": "A member cannot block themselves."})
        target = lock_user_eligibility(blocked_id, error_field="blocked_id")
        if target.role != User.Role.MEMBER or not _known_community_member(blocked_id):
            raise ValidationError({"blocked_id": "Select a community member."})
        block = (
            CommunityBlock.objects.select_for_update()
            .filter(blocker=actor, blocked_id=blocked_id)
            .first()
        )
        changed = False
        if block is None:
            if expected_version != 0 or not is_active:
                raise CommunityConflict()
            block = CommunityBlock.objects.create(blocker=actor, blocked_id=blocked_id)
            changed = True
        elif block.is_active != is_active:
            if expected_version != block.version:
                raise CommunityConflict()
            block.is_active = is_active
            block.version += 1
            block.save(update_fields=["is_active", "version", "updated_at"])
            changed = True
        if changed:
            _event(actor, "block_changed", block)
        pending = False
        if is_active:
            from video.services import invalidate_block_pair

            pending = bool(invalidate_block_pair(actor.pk, blocked_id))
        block.video_enforcement_pending = pending
        return block


def _snapshot_target(actor, target_type, target_id):
    if target_type == CommunityReport.Target.POST:
        row = get_object_or_404(CommunityPost, pk=target_id)
        return {
            "target_type": target_type,
            "author_id": str(row.author_id),
            "body": decrypt_json(row.body_ciphertext)["body"],
            "status": row.status,
        }
    if target_type == CommunityReport.Target.COMMENT:
        row = get_object_or_404(CommunityComment, pk=target_id)
        return {
            "target_type": target_type,
            "post_id": str(row.post_id),
            "author_id": str(row.author_id),
            "body": decrypt_json(row.body_ciphertext)["body"],
            "status": row.status,
        }
    if target_type == CommunityReport.Target.MEMBER:
        if actor.pk == target_id:
            raise ValidationError({"target_id": "Select another community member."})
        if not User.objects.filter(
            pk=target_id, role=User.Role.MEMBER
        ).exists() or not _known_community_member(target_id):
            from rest_framework.exceptions import NotFound

            raise NotFound()
        alias = (
            CommunityProfile.objects.filter(user_id=target_id)
            .values_list("display_name", flat=True)
            .first()
        )
        return {"target_type": target_type, "display_name": alias or "Member"}
    from community_sessions.services import can_report_session

    if not can_report_session(actor, target_id):
        from rest_framework.exceptions import NotFound

        raise NotFound()
    return {"target_type": target_type, "session_id": str(target_id)}


@transaction.atomic
def create_report(*, actor, submission_id, target_type, target_id, reason_code, statement):
    _text(statement, 4000, "statement")
    if target_type not in CommunityReport.Target.values or reason_code not in {
        "harassment",
        "inappropriate_content",
        "privacy",
        "safety",
        "other",
    }:
        raise ValidationError("Unsupported report type or reason.")
    actor = _lock_actor(actor)
    with policy_lock():
        require_member(actor)
        digest = fingerprint_json(
            {
                "target_type": target_type,
                "target_id": str(target_id),
                "reason_code": reason_code,
                "statement": statement,
            }
        )
        existing = CommunityReport.objects.filter(
            reporter=actor, submission_id=submission_id
        ).first()
        if existing:
            if not hmac.compare_digest(existing.payload_digest, digest):
                raise CommunityConflict("The submission identifier was used for different content.")
            return existing, False
        snapshot = _snapshot_target(actor, target_type, target_id)
        report = CommunityReport.objects.create(
            reporter=actor,
            submission_id=submission_id,
            payload_digest=digest,
            target_type=target_type,
            target_id=target_id,
            statement_ciphertext=encrypt_json({"reason_code": reason_code, "statement": statement}),
            snapshot_ciphertext=encrypt_json(snapshot),
        )
        _event(actor, "report_created", report)
        enqueue(
            "community.report_created",
            {"report_id": str(report.pk)},
            dedupe_key=f"community-report:{report.pk}",
        )
        return report, True


@transaction.atomic
def moderate_content(*, actor, target_type, target_id, expected_version, action, note):
    _text(note, 4000)
    if target_type not in {"post", "comment"} or action not in {"remove", "restore"}:
        raise ValidationError("Unsupported content action.")
    actor = _lock_actor(actor)
    with policy_lock():
        require_moderator(actor)
        model = CommunityPost if target_type == "post" else CommunityComment
        row = get_object_or_404(model.objects.select_for_update(), pk=target_id)
        if row.version != expected_version:
            raise CommunityConflict()
        status = (
            CommunityPost.Status.REMOVED if action == "remove" else CommunityPost.Status.VISIBLE
        )
        if row.status == status:
            raise CommunityConflict("The content already has that status.")
        row.status = status
        row.version += 1
        row.save(update_fields=["status", "version", "updated_at"])
        _event(actor, f"content_{action}", row, note)
        return row


@transaction.atomic
def moderate_report(*, actor, report_id, expected_version, action, note, resolution_code=""):
    _text(note, 4000)
    if action not in {"start", "resolve", "reopen"} or (
        action == "resolve" and resolution_code not in {"action_taken", "dismissed", "escalated"}
    ):
        raise ValidationError("Unsupported report action or resolution.")
    actor = _lock_actor(actor)
    with policy_lock():
        require_moderator(actor)
        row = get_object_or_404(CommunityReport.objects.select_for_update(), pk=report_id)
        if row.version != expected_version:
            raise CommunityConflict()
        desired = {
            "start": CommunityReport.Status.IN_REVIEW,
            "resolve": CommunityReport.Status.RESOLVED,
            "reopen": CommunityReport.Status.OPEN,
        }[action]
        if (action == "reopen") != (
            row.status == CommunityReport.Status.RESOLVED
        ) or desired == row.status:
            raise CommunityConflict("This report transition is not available.")
        row.status = desired
        row.version += 1
        row.resolved_at = timezone.now() if action == "resolve" else None
        row.save(update_fields=["status", "version", "resolved_at", "updated_at"])
        _event(
            actor,
            f"report_{action}",
            row,
            f"{resolution_code}: {note}" if resolution_code else note,
        )
        return row


@transaction.atomic
def restrict_member(
    *, actor, member_id, expected_version, is_suspended, suspended_until=None, note
):
    _text(note, 4000)
    if suspended_until is not None and (not is_suspended or suspended_until <= timezone.now()):
        raise ValidationError({"suspended_until": "Use a future suspension deadline."})
    actor = _lock_actor(actor)
    with policy_lock():
        require_moderator(actor)
        target = lock_user_eligibility(member_id, error_field="member_id")
        if target.role != User.Role.MEMBER:
            raise ValidationError({"member_id": "Select a member account."})
        row = CommunityRestriction.objects.select_for_update().filter(user=target).first()
        if row is None:
            if expected_version != 0:
                raise CommunityConflict()
            row = CommunityRestriction.objects.create(
                user=target,
                is_suspended=is_suspended,
                suspended_until=suspended_until if is_suspended else None,
            )
        else:
            if row.version != expected_version:
                raise CommunityConflict()
            row.is_suspended = is_suspended
            row.suspended_until = suspended_until if is_suspended else None
            row.version += 1
            row.save(update_fields=["is_suspended", "suspended_until", "version", "updated_at"])
        _event(actor, "restriction_changed", row, note)
        pending = False
        if is_suspended:
            from video.services import invalidate_community_user

            pending = bool(invalidate_community_user(member_id, "community_suspension"))
        row.video_enforcement_pending = pending
        return row


@transaction.atomic
def set_moderator(*, actor, user_id, is_active):
    actor = _lock_actor(actor)
    with policy_lock():
        if not actor.is_active or actor.email_verified_at is None or actor.role != User.Role.ADMIN:
            raise PermissionDenied("An active verified administrator is required.")
        target = lock_user_eligibility(user_id, error_field="user_id")
        if is_active and (
            not target.is_active
            or target.email_verified_at is None
            or target.role not in STAFF_ROLES
        ):
            raise ValidationError("Moderator grants require eligible staff accounts.")
        row = CommunityModerator.objects.select_for_update().filter(user=target).first()
        if row is None:
            if not is_active:
                return None, False
            row = CommunityModerator.objects.create(user=target)
            changed = True
        elif row.is_active != is_active:
            row.is_active = is_active
            row.version += 1
            row.save(update_fields=["is_active", "version", "updated_at"])
            changed = True
        else:
            changed = False
        if changed:
            _event(actor, "moderator_changed", row)
            if not is_active:
                from video.services import invalidate_community_user

                invalidate_community_user(user_id, "moderator_grant_revoked")
        return row, changed
