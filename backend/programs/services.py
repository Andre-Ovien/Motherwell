import hmac

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from accounts.models import User
from community.policy import require_member as require_community_member
from community_sessions.services import member_sessions
from core.audit import record_event
from core.crypto import decrypt_json, encrypt_json, fingerprint_json
from core.outbox import enqueue
from enrollment.models import Enrollment

from .models import (
    Announcement,
    AnnouncementEvent,
    ProgramActivity,
    ProgramPublication,
    PublicationEvent,
)
from .policy import (
    publication_lock,
    require_editor,
    require_member,
)
from .serializers import CreateAnnouncementSerializer, CreatePublicationSerializer


class ProgramConflict(APIException):
    status_code = 409
    default_detail = "The program record changed. Reload before trying again."
    default_code = "program_conflict"


MODELS = {"publication": ProgramPublication, "announcement": Announcement}
CREATE_SERIALIZERS = {
    "publication": CreatePublicationSerializer,
    "announcement": CreateAnnouncementSerializer,
}


def _editor(actor):
    actor = get_object_or_404(User.objects.select_for_update(no_key=True), pk=actor.pk)
    return require_editor(actor)


def _canonical(values):
    return {
        key: value.isoformat()
        if hasattr(value, "isoformat")
        else str(value)
        if key == "submission_id"
        else value
        for key, value in values.items()
    }


def _body(kind, values):
    if kind == "publication":
        return {key: values[key] for key in ["overview", "services"]}
    return {"body": values["body"]}


def _fields(kind, values):
    fields = {"title": values["title"], "content_ciphertext": encrypt_json(_body(kind, values))}
    if kind == "announcement":
        fields.update(visible_from=values["visible_from"], expires_at=values["expires_at"])
    return fields


def _snapshot(row):
    data = {"title": row.title, **decrypt_json(row.content_ciphertext)}
    if isinstance(row, ProgramPublication):
        data["revision"] = row.revision
    else:
        data.update(
            visible_from=row.visible_from.isoformat(),
            expires_at=row.expires_at.isoformat() if row.expires_at else None,
        )
    return data


def _event(row, actor, action, previous="", *, note=""):
    if isinstance(row, ProgramPublication):
        cls, relation = PublicationEvent, "publication"
    else:
        cls, relation = AnnouncementEvent, "announcement"
    cls.objects.create(
        **{relation: row},
        actor=actor,
        action=action,
        from_status=previous,
        to_status=row.status,
        version=row.version,
        evidence_ciphertext=encrypt_json({"note": note, "content": _snapshot(row)}),
    )
    record_event(
        actor, f"program.{relation}.{action}", row, {"status": row.status, "version": row.version}
    )


@transaction.atomic
def create_content(*, actor, kind, **values):
    if kind not in MODELS:
        raise ValidationError("Unsupported program content.")
    data = CREATE_SERIALIZERS[kind](data=values)
    data.is_valid(raise_exception=True)
    values = data.validated_data
    digest = fingerprint_json([kind, _canonical(values)])
    actor = _editor(actor)
    with publication_lock():
        model = MODELS[kind]
        existing = model.objects.filter(
            creator=actor, submission_id=values["submission_id"]
        ).first()
        if existing:
            if not hmac.compare_digest(existing.payload_digest, digest):
                raise ProgramConflict("Submission ID was used for different content.")
            return existing, False
        extra = {"revision": values["revision"]} if kind == "publication" else {}
        if (
            kind == "publication"
            and ProgramPublication.objects.filter(revision=values["revision"]).exists()
        ):
            raise ProgramConflict("This program revision already exists.")
        row = model.objects.create(
            creator=actor,
            submission_id=values["submission_id"],
            payload_digest=digest,
            **_fields(kind, values),
            **extra,
        )
        _event(row, actor, "created")
        return row, True


@transaction.atomic
def act_on_content(*, actor, kind, content_id, expected_version, action, changes=None, note=""):
    from .serializers import AnnouncementActionSerializer, PublicationActionSerializer

    if kind not in MODELS:
        raise ValidationError("Unsupported program content.")
    input_data = {"expected_version": expected_version, "action": action, "note": note}
    if changes is not None:
        input_data["changes"] = changes
    validator = (
        PublicationActionSerializer if kind == "publication" else AnnouncementActionSerializer
    )(data=input_data)
    validator.is_valid(raise_exception=True)
    values = validator.validated_data
    actor = _editor(actor)
    with publication_lock():
        row = get_object_or_404(MODELS[kind].objects.select_for_update(), pk=content_id)
        if row.version != values["expected_version"]:
            raise ProgramConflict()
        old = row.status
        if action == "update":
            if row.status != "draft":
                raise ProgramConflict(
                    "Only drafts can be edited. Publish a replacement to change content."
                )
            for field, value in _fields(kind, values["changes"]).items():
                setattr(row, field, value)
        elif action == "publish":
            if row.status != "draft":
                raise ProgramConflict("Only drafts can be published.")
            if (
                isinstance(row, Announcement)
                and row.expires_at
                and row.expires_at <= timezone.now()
            ):
                raise ValidationError(
                    {"expires_at": "An expired announcement cannot be published."}
                )
            if isinstance(row, ProgramPublication):
                current = (
                    ProgramPublication.objects.select_for_update().filter(is_current=True).first()
                )
                if current:
                    if row.revision <= current.revision:
                        raise ProgramConflict("Publish a revision newer than the current program.")
                    current.status = "withdrawn"
                    current.is_current = False
                    current.withdrawn_at = timezone.now()
                    current.version += 1
                    current.save()
                    _event(current, actor, "superseded", "published")
                row.is_current = True
            row.status = "published"
            row.published_at = timezone.now()
        elif action == "withdraw":
            if row.status != "published":
                raise ProgramConflict("Only published content can be withdrawn.")
            row.status = "withdrawn"
            row.withdrawn_at = timezone.now()
            if isinstance(row, ProgramPublication):
                row.is_current = False
        row.version += 1
        row.save()
        _event(row, actor, action, old, note=values["note"])
        if isinstance(row, Announcement) and action == "publish":
            event = enqueue(
                "programs.announcement_published",
                {"announcement_id": str(row.pk), "version": row.version},
                dedupe_key=f"announcement:{row.pk}:{row.version}",
            )
            if row.visible_from > event.available_at:
                event.available_at = row.visible_from
                event.save(update_fields=["available_at", "updated_at"])
        return row


def my_program(actor):
    actor = require_member(actor)
    enrollment = (
        Enrollment.objects.filter(member=actor)
        .only("id", "member_id", "status", "version", "submitted_at", "approved_at")
        .first()
    )
    current = ProgramPublication.objects.filter(is_current=True, status="published").first()
    community_access = False
    sessions = []
    try:
        require_community_member(actor)
    except PermissionDenied:
        pass
    else:
        community_access = True
        sessions = list(
            member_sessions(actor)
            .order_by("starts_at", "id")
            .defer("description_ciphertext", "payload_digest")[:5]
        )
    return {
        "enrollment": enrollment,
        "program": current,
        "community_access": community_access,
        "upcoming_sessions": sessions,
        "activities": ProgramActivity.objects.filter(member=actor, ends_at__gt=timezone.now())[
            :100
        ],
        "session_history_url": "/api/v1/community/sessions/?scope=mine"
        if community_access
        else None,
        "announcements_url": "/api/v1/program/announcements/",
        "participation_url": "/api/v1/program/participation/",
    }
