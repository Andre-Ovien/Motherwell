from .models import AuditEvent

SAFE_METADATA_KEYS = {
    "status",
    "version",
    "category",
    "fields",
    "reason_code",
    "assigned_to",
    "session_id",
    "document_id",
    "document_version",
    "member_id",
    "event_id",
}


def _event_fields(actor, action, target, metadata):
    metadata = metadata or {}
    if set(metadata) - SAFE_METADATA_KEYS:
        raise ValueError("Audit metadata must contain approved operational fields only.")
    return dict(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        target_type=target._meta.label_lower,
        target_id=str(target.pk),
        metadata=metadata,
    )


def record_event(actor, action, target, metadata=None):
    return AuditEvent.objects.create(**_event_fields(actor, action, target, metadata))


def record_events(actor, action, targets, metadata=None):
    return AuditEvent.objects.bulk_create(
        [AuditEvent(**_event_fields(actor, action, target, metadata)) for target in targets]
    )
