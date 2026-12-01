import hashlib
import hmac
import json
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from accounts.staff_assurance import allows_staff_session

from .crypto import decrypt_json, encrypt_json, fingerprint_json
from .models import IdempotencyRecord


def idempotent(operation, *, max_replay_age_seconds=None, allow_expired_replay=False):
    """One committed effect per actor/operation/key within the retention window.

    Authentication and permissions run before this decorator. Object-scoped views
    must recheck access in initial() or check_idempotency_access(), including replay.
    No network I/O belongs in the decorated transaction; enqueue an outbox event.
    Only domains with durable application receipts may opt into replay of an
    expired successful snapshot. Explicit credential replay-age limits remain
    hard limits, and all current access/digest checks still precede replay.
    """

    def decorate(method):
        @wraps(method)
        def wrapped(view, request, *args, **kwargs):
            key = request.headers.get("Idempotency-Key", "")
            if (
                not 8 <= len(key) <= 200
                or not key.isascii()
                or any(not 33 <= ord(c) <= 126 for c in key)
            ):
                raise ValidationError(
                    {
                        "idempotency_key": "An 8-200 character ASCII Idempotency-Key header is required."
                    }
                )
            key_digest = hashlib.sha256(key.encode()).hexdigest()
            request_digest = fingerprint_json(
                {"method": request.method, "path": request.get_full_path(), "body": request.data}
            )
            with transaction.atomic():
                # Lock order is user -> session -> domain rows. A disable, logout
                # or credential change cannot commit between this check and the
                # protected write/replay. Also discard a stale authenticated User.
                actor = (
                    get_user_model().objects.select_for_update(no_key=True).get(pk=request.user.pk)
                )
                if not actor.is_active:
                    raise PermissionDenied("This account cannot perform this action.")
                from accounts.models import AuthSession

                if isinstance(request.auth, AuthSession):
                    session = (
                        AuthSession.objects.select_for_update()
                        .filter(
                            pk=request.auth.pk,
                            user=actor,
                            access_digest=request.auth.access_digest,
                            revoked_at__isnull=True,
                            access_expires_at__gt=timezone.now(),
                            refresh_expires_at__gt=timezone.now(),
                        )
                        .first()
                    )
                    if (
                        session is None
                        or actor.email_verified_at is None
                        or (actor.role != "member" and not allows_staff_session(session, actor))
                    ):
                        raise AuthenticationFailed("Invalid credentials.")
                    request.auth = session
                request.user = actor
                view.check_permissions(request)
                hook = getattr(view, "check_idempotency_access", None)
                if hook:
                    hook(request, *args, **kwargs)
                lookup = {"actor": request.user, "operation": operation, "key_digest": key_digest}
                try:
                    # A savepoint is essential: a uniqueness conflict must not poison
                    # the outer transaction while another request commits its result.
                    with transaction.atomic():
                        record = IdempotencyRecord.objects.create(
                            **lookup,
                            request_digest=request_digest,
                            expires_at=timezone.now()
                            + timedelta(seconds=settings.IDEMPOTENCY_RETENTION_SECONDS),
                        )
                    created = True
                except IntegrityError:
                    try:
                        record = IdempotencyRecord.objects.select_for_update().get(**lookup)
                    except IdempotencyRecord.DoesNotExist:
                        # A cleanup worker may have removed an expired key after
                        # the unique conflict. Do not turn that race into a 500.
                        return Response(
                            {"code": "idempotency_expired", "detail": "Use a new idempotency key."},
                            status=409,
                        )
                    created = False
                if not created:
                    if not hmac.compare_digest(record.request_digest, request_digest):
                        return Response(
                            {
                                "code": "idempotency_conflict",
                                "detail": "This key was used for a different request.",
                            },
                            status=409,
                        )
                    replay_now = timezone.now()
                    if (
                        record.expires_at <= replay_now
                        and not (allow_expired_replay and 200 <= record.response_status < 300)
                    ) or (
                        max_replay_age_seconds is not None
                        and record.created_at + timedelta(seconds=max_replay_age_seconds)
                        <= replay_now
                    ):
                        return Response(
                            {"code": "idempotency_expired", "detail": "Use a new idempotency key."},
                            status=409,
                        )
                    if not record.response_status:
                        return Response({"code": "request_in_progress"}, status=409)
                    response_data = decrypt_json(record.response_ciphertext)
                    replay_validator = getattr(view, "validate_idempotency_replay", None)
                    if replay_validator:
                        replay_validator(request, response_data)
                    return Response(
                        response_data,
                        status=record.response_status,
                        headers={"Idempotency-Replayed": "true"},
                    )
                response = method(view, request, *args, **kwargs)
                if not 200 <= response.status_code < 300:
                    # Rejected writes must not retain a key or partial effects.
                    transaction.set_rollback(True)
                    return response
                raw = JSONRenderer().render(response.data)
                if len(raw) > settings.IDEMPOTENCY_RESPONSE_MAX_BYTES:
                    raise ValidationError(
                        "Mutation response exceeds the idempotency snapshot limit."
                    )
                record.response_ciphertext = encrypt_json(json.loads(raw))
                record.response_status = response.status_code
                record.save(update_fields=["response_ciphertext", "response_status", "updated_at"])
                return response

        return wrapped

    return decorate
