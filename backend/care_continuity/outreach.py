"""Authoritative private outreach independent of a member-initiated chat pickup."""

from datetime import timedelta
from hashlib import sha256
from uuid import UUID, uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import CareAssignment, User

from .models import Offer, RingDelivery, VoipDevice


class CallConflict(Exception):
    pass


def _actor(actor):
    if not getattr(actor, "is_authenticated", False) or not actor.is_active:
        raise PermissionDenied


def _lock_participants(provider_id, member_id):
    # Account changes lock users before assignments, and an invitation
    # may expire an existing offer before reserving either account's slot.
    participants = list(
        User.objects.select_for_update(no_key=True)
        .filter(pk__in=(provider_id, member_id), is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    if len(participants) != 2:
        raise PermissionDenied


def _assignment(actor, member_id, *, lock=False):
    _actor(actor)
    query = CareAssignment.objects
    if lock:
        _lock_participants(actor.pk, member_id)
        query = query.select_for_update(of=("self",))
    row = query.filter(
        staff_id=actor.pk,
        member_id=member_id,
        is_active=True,
        staff__is_active=True,
        member__is_active=True,
    ).first()
    if not row:
        raise PermissionDenied
    return row


def _expire(now, pair):
    # Expired or superseded invitations must not occupy either party's slot.
    open_rows = Offer.objects.filter(pair, ended__isnull=True)
    open_rows.filter(
        Q(assignment__is_active=False) | Q(provider__is_active=False) | Q(member__is_active=False)
    ).update(status="revoked", ended=now)
    open_rows.filter(status="ringing", ring_until__lte=now).update(status="missed", ended=now)
    open_rows.filter(status="answered", created__lte=now - timedelta(minutes=30)).update(
        status="ended", ended=now
    )


def _key(value):
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        raise ValidationError("Invalid call identifier.") from None


@transaction.atomic
def invite(provider, member_id, mode, request_id, *, canonical_call_id=None):
    if mode not in {"audio", "video"}:
        raise ValidationError("Choose an audio or video call.")
    key = _key(request_id)
    assignment = _assignment(provider, member_id, lock=True)
    now = timezone.now()
    pair = Q(member_id=member_id) | Q(provider=provider)
    _expire(now, pair)
    prior = Offer.objects.filter(provider=provider, request_id=key).first()
    if prior:
        if (
            prior.assignment_id != assignment.pk
            or prior.mode != mode
            or (canonical_call_id and prior.id != _key(canonical_call_id))
        ):
            raise CallConflict("Request was used for a different call.")
        return prior
    if Offer.objects.filter(pair, ended__isnull=True).exists():
        raise CallConflict("A call is already in progress.")
    extra = {"id": _key(canonical_call_id)} if canonical_call_id else {}
    try:
        with transaction.atomic():
            row = Offer.objects.create(
                assignment=assignment,
                member_id=member_id,
                provider=provider,
                request_id=key,
                mode=mode,
                created=now,
                ring_until=now + timedelta(seconds=40),
                **extra,
            )
    except IntegrityError:
        raise CallConflict("Another call was just opened.") from None
    RingDelivery.objects.bulk_create(
        [
            RingDelivery(offer=row, device_id=d, retry_at=now)
            for d in VoipDevice.objects.filter(owner_id=member_id, active=True).values_list(
                "pk", flat=True
            )
        ]
    )
    return row


def incoming(member):
    _actor(member)
    now = timezone.now()
    return Offer.objects.filter(
        member=member,
        status="ringing",
        ring_until__gt=now,
        ended__isnull=True,
        assignment__is_active=True,
        provider__is_active=True,
    ).first()


@transaction.atomic
def act(actor, key, action):
    _actor(actor)
    key = _key(key)
    offers = Offer.objects.filter(Q(member=actor) | Q(provider=actor), pk=key)
    participants = offers.values_list("provider_id", "member_id", "assignment_id").first()
    if participants is None:
        raise PermissionDenied
    provider_id, member_id, assignment_id = participants
    _lock_participants(provider_id, member_id)
    if (
        not CareAssignment.objects.select_for_update()
        .filter(pk=assignment_id, is_active=True)
        .exists()
    ):
        raise PermissionDenied
    # Only this offer can affect the requested action. Other invitations
    # expire during invitation creation or periodic reconciliation.
    now = timezone.now()
    _expire(now, Q(pk=key))
    offer = offers.select_for_update().first()
    if not offer:
        raise PermissionDenied
    if action in {"accept", "decline"} and actor.pk != offer.member_id:
        raise PermissionDenied
    if action == "cancel" and actor.pk != offer.provider_id:
        raise PermissionDenied
    if action == "read":
        return offer
    if action == "accept":
        if offer.status == "answered":
            return offer
        if offer.status != "ringing" or offer.ring_until <= now:
            raise CallConflict("Call is no longer ringing.")
        offer.status = "answered"
    elif action in {"cancel", "decline", "hangup"}:
        if offer.ended:
            return offer
        if action in {"cancel", "decline"} and offer.status != "ringing":
            raise CallConflict("The call has already been answered.")
        offer.status = {"cancel": "cancelled", "decline": "declined", "hangup": "ended"}[action]
        offer.ended = now
    else:
        raise ValidationError("Unknown call action.")
    offer.save(update_fields=["status", "ended"])
    return offer


@transaction.atomic
def register_device(member, token, *, seal):
    _actor(member)
    if not isinstance(token, str) or len(token) != 64:
        raise ValidationError("Invalid device token.")
    try:
        binary = bytes.fromhex(token)
    except ValueError:
        raise ValidationError("Invalid device token.") from None
    if len(binary) != 32:
        raise ValidationError("Invalid device token.")
    row, created = VoipDevice.objects.select_for_update().get_or_create(
        token_digest=sha256(binary).hexdigest(),
        defaults={"owner": member, "sealed_token": seal(binary), "registered": timezone.now()},
    )
    if not created:
        if row.owner_id != member.pk or not row.active:
            row.binding = uuid4()
        row.owner, row.sealed_token, row.active, row.registered = (
            member,
            seal(binary),
            True,
            timezone.now(),
        )
        row.save(update_fields=["owner", "sealed_token", "active", "registered", "binding"])
    return row


def unregister_device(member, device_id):
    _actor(member)
    return VoipDevice.objects.filter(owner=member, pk=_key(device_id)).update(active=False)
