import hmac
from contextlib import contextmanager

from django.db import connection, transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from accounts.models import AuthSession, User
from core.audit import record_event
from core.crypto import encrypt_json, fingerprint_json

from .models import Notification, NotificationPreference, PushDelivery, PushDevice

KINDS = {"messages", "program", "sessions", "community", "care"}
PREFERENCE_FIELDS = ("push_enabled", "messages", "program", "sessions", "community", "care")
MAX_DEVICES = 5


class Conflict(APIException):
    status_code = 409
    default_detail = "The record changed. Reload before submitting a new action."
    default_code = "version_conflict"


@contextmanager
def device_policy_lock():
    if not connection.in_atomic_block:
        raise RuntimeError("The device policy lock requires a transaction.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s,%s)", [1515870810, 1])
    yield


def _actor(actor):
    user = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    if not user.is_active or user.email_verified_at is None:
        raise PermissionDenied("This account cannot manage notifications.")
    return user


def _session(actor, auth_session):
    if not isinstance(auth_session, AuthSession):
        raise PermissionDenied("A current authenticated session is required.")
    now = timezone.now()
    current = (
        AuthSession.objects.select_for_update()
        .filter(
            pk=auth_session.pk,
            user=actor,
            revoked_at__isnull=True,
            access_expires_at__gt=now,
            refresh_expires_at__gt=now,
        )
        .first()
    )
    if current is None or (actor.role != User.Role.MEMBER and current.mfa_verified_at is None):
        raise PermissionDenied("A current authenticated session is required.")
    return current


def usable_devices():
    now = timezone.now()
    return PushDevice.objects.filter(
        is_active=True,
        user__is_active=True,
        user__email_verified_at__isnull=False,
        auth_session__user_id=F("user_id"),
        auth_session__revoked_at__isnull=True,
        auth_session__refresh_expires_at__gt=now,
    ).filter(Q(user__role=User.Role.MEMBER) | Q(auth_session__mfa_verified_at__isnull=False))


@transaction.atomic
def register_device(*, actor, auth_session, installation_id, platform, token, expected_version):
    if platform not in PushDevice.Platform.values:
        raise ValidationError({"platform": "Use ios or android."})
    if (
        not isinstance(token, str)
        or not 20 <= len(token) <= 4096
        or not token.isascii()
        or any(not 33 <= ord(character) <= 126 for character in token)
    ):
        raise ValidationError({"token": "Use a valid push registration token."})
    actor = _actor(actor)
    session = _session(actor, auth_session)
    digest = fingerprint_json(["fcm-device", token])
    with device_policy_lock():
        device = (
            PushDevice.objects.select_for_update().filter(installation_id=installation_id).first()
        )
        if device is not None and device.user_id != actor.pk:
            raise Conflict("This installation cannot be registered to this account.")
        if (device.version if device else 0) != expected_version:
            raise Conflict()
        # Possession of a push token is insufficient to steal another live
        # account's installation. Expired/logged-out bindings can be retired.
        duplicate = PushDevice.objects.filter(token_digest=digest, is_active=True)
        if device:
            duplicate = duplicate.exclude(pk=device.pk)
        live_duplicates = usable_devices().filter(pk__in=duplicate.values("pk"))
        if live_duplicates.exists():
            raise Conflict("The push token is already registered to a current installation.")
        duplicate.update(
            is_active=False,
            token_ciphertext="",
            version=F("version") + 1,
            updated_at=timezone.now(),
        )
        active_count = usable_devices().filter(user=actor)
        if device:
            active_count = active_count.exclude(pk=device.pk)
        if active_count.count() >= MAX_DEVICES:
            raise ValidationError({"installation_id": "Unregister a device before adding another."})
        if device is None:
            device = PushDevice.objects.create(
                user=actor,
                auth_session=session,
                installation_id=installation_id,
                platform=platform,
                token_digest=digest,
                token_ciphertext=encrypt_json({"token": token}),
            )
            created = True
        else:
            if (
                device.is_active
                and device.auth_session_id == session.pk
                and device.platform == platform
                and hmac.compare_digest(device.token_digest, digest)
            ):
                return device, False
            device.auth_session = session
            device.platform = platform
            device.token_digest = digest
            device.token_ciphertext = encrypt_json({"token": token})
            device.is_active = True
            device.version += 1
            device.save(
                update_fields=[
                    "auth_session",
                    "platform",
                    "token_digest",
                    "token_ciphertext",
                    "is_active",
                    "version",
                    "updated_at",
                ]
            )
            created = False
        record_event(actor, "notifications.device_registered", device, {"version": device.version})
        return device, created


@transaction.atomic
def unregister_device(*, actor, device_id, expected_version):
    actor = _actor(actor)
    with device_policy_lock():
        from django.shortcuts import get_object_or_404

        device = get_object_or_404(PushDevice.objects.select_for_update(), pk=device_id, user=actor)
        if device.version != expected_version:
            raise Conflict()
        if device.is_active:
            device.is_active = False
            device.token_ciphertext = ""
            device.version += 1
            device.save(update_fields=["is_active", "token_ciphertext", "version", "updated_at"])
            record_event(
                actor, "notifications.device_unregistered", device, {"version": device.version}
            )
        return device


@transaction.atomic
def update_preferences(*, actor, expected_version, **changes):
    actor = _actor(actor)
    if (
        not changes
        or set(changes) - set(PREFERENCE_FIELDS)
        or any(type(v) is not bool for v in changes.values())
    ):
        raise ValidationError("Submit notification preference booleans.")
    pref = NotificationPreference.objects.select_for_update().filter(user=actor).first()
    if (pref.version if pref else 0) != expected_version:
        raise Conflict()
    if pref is None:
        pref = NotificationPreference.objects.create(user=actor, **changes)
    elif any(getattr(pref, key) != value for key, value in changes.items()):
        for key, value in changes.items():
            setattr(pref, key, value)
        pref.version += 1
        pref.save(update_fields=[*changes, "version", "updated_at"])
    else:
        return pref
    record_event(actor, "notifications.preferences_updated", pref, {"version": pref.version})
    return pref


def queue_deliveries(notifications):
    """A bounded SQL fanout, safe to call inside the source transaction.

    Registration never replays the historical inbox onto a newly bound device.
    Source authorization is rechecked by the delivery worker before provider IO.
    """
    if len(notifications) > 100:
        raise ValueError("Notification batches are limited to 100.")
    by_recipient = {}
    now = timezone.now()
    for notification in notifications:
        if notification.kind not in KINDS:
            raise ValueError("Unsupported notification category.")
        if notification.expires_at is None or notification.expires_at > now:
            by_recipient.setdefault(notification.recipient_id, []).append(notification)
    devices = (
        usable_devices()
        .filter(user_id__in=by_recipient, user__notificationpreference__push_enabled=True)
        .select_related("user__notificationpreference")
    )
    pending = []
    # At most 5 current registrations per recipient are allowed by the service;
    # a hard SQL limit also bounds memory if privileged writes bypass it.
    for device in devices.order_by("user_id", "id")[:501]:
        preference = device.user.notificationpreference
        for notification in by_recipient[device.user_id]:
            if getattr(preference, notification.kind):
                pending.append(
                    PushDelivery(
                        notification=notification,
                        device=device,
                        device_version=device.version,
                        available_at=now,
                    )
                )
    PushDelivery.objects.bulk_create(pending, ignore_conflicts=True, batch_size=500)
    return len(pending)


@transaction.atomic
def create_notification(
    *, recipient_id, source_key, kind, target_type, target_id, source_version=1, expires_at=None
):
    if kind not in KINDS or not 1 <= len(source_key) <= 200 or not 1 <= len(target_type) <= 60:
        raise ValueError("Invalid notification metadata.")
    defaults = dict(
        kind=kind,
        target_type=target_type,
        target_id=target_id,
        source_version=source_version,
        expires_at=expires_at,
    )
    row, created = Notification.objects.get_or_create(
        recipient_id=recipient_id, source_key=source_key, defaults=defaults
    )
    if any(str(getattr(row, key)) != str(value) for key, value in defaults.items()):
        raise ValueError("A notification source key was reused with different metadata.")
    # Retrying inbox materialization cannot duplicate the per-device operation.
    if created:
        queue_deliveries([row])
    return row, created
