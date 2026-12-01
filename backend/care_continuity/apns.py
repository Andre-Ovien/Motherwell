"""Send genuine incoming calls via Apple's HTTP/2 provider API."""

import time
from uuid import UUID

import httpx
import jwt


class PushRejected(Exception):
    def __init__(self, status, reason, invalid_since=None):
        self.status = status
        self.reason = reason
        self.invalid_since = invalid_since
        super().__init__(f"APNs status {status}")


class AppleVoip:
    def __init__(
        self, *, team_id, key_id, key_pem, bundle_id, sandbox, client=None, clock=time.time
    ):
        if not all([team_id, key_id, key_pem, bundle_id]):
            raise ValueError("Missing Apple push configuration")
        self.team_id, self.key_id, self.key_pem = team_id, key_id, key_pem
        self.topic = bundle_id + ".voip"
        self.host = "api.sandbox.push.apple.com" if sandbox else "api.push.apple.com"
        self.clock = clock
        self.client = client or httpx.Client(http2=True, timeout=5, trust_env=False)
        self.owns_client = client is None
        self.jwt, self.issued = "", 0

    def close(self):
        if self.owns_client:
            self.client.close()

    def send(self, token, offer, binding):
        if len(token) != 32:
            raise ValueError("Invalid Apple device token")
        now = int(self.clock())
        if now >= offer.ring_until.timestamp():
            raise ValueError("Offer expired")
        if not self.jwt or not 0 <= now - self.issued < 3000:
            self.jwt = jwt.encode(
                {"iss": self.team_id, "iat": now},
                self.key_pem,
                headers={"kid": self.key_id},
                algorithm="ES256",
            )
            self.issued = now
        response = self.client.post(
            f"https://{self.host}/3/device/{token.hex()}",
            headers={
                "authorization": "bearer " + self.jwt,
                "apns-topic": self.topic,
                "apns-push-type": "voip",
                "apns-priority": "10",
                "apns-expiration": "0",
                "apns-id": str(UUID(str(offer.id))),
            },
            json={
                "aps": {},
                "call_id": str(offer.id),
                "mode": offer.mode,
                "registration": str(binding),
                "expires_at": int(offer.ring_until.timestamp()),
            },
        )
        if response.status_code != 200:
            try:
                body = response.json()
            except ValueError:
                body = {}
            if not isinstance(body, dict):
                body = {}
            raise PushRejected(response.status_code, body.get("reason", ""), body.get("timestamp"))


def deliver_one(push, *, unseal):
    """Lease one delivery. An active lease can be reclaimed after worker termination."""
    from datetime import timedelta
    from uuid import uuid4

    from django.db import transaction
    from django.utils import timezone

    from .models import RingDelivery, VoipDevice

    now = timezone.now()
    with transaction.atomic():
        query = RingDelivery.objects.select_for_update().filter(
            state__in=["pending", "leased"], retry_at__lte=now
        )
        delivery = query.order_by("retry_at", "pk").first()
        if not delivery:
            return False
        offer, device = delivery.offer, delivery.device
        if (
            offer.status != "ringing"
            or offer.ended is not None
            or offer.ring_until <= now
            or not device.active
            or device.owner_id != offer.member_id
            or not offer.assignment.is_active
            or not offer.member.is_active
            or not offer.provider.is_active
        ):
            delivery.state = "obsolete"
            delivery.save(update_fields=["state"])
            return True
        lease = uuid4()
        delivery.state, delivery.lease, delivery.retry_at = (
            "leased",
            lease,
            now + timedelta(seconds=8),
        )
        delivery.tries += 1
        delivery.save(update_fields=["state", "lease", "retry_at", "tries"])
    state = "sent"
    try:
        push.send(unseal(bytes(device.sealed_token)), offer, device.binding)
    except PushRejected as exc:
        if exc.status == 410 and isinstance(exc.invalid_since, (float, int)):
            VoipDevice.objects.filter(
                pk=device.pk,
                owner_id=offer.member_id,
                registered=device.registered,
                registered__lte=timezone.datetime.fromtimestamp(
                    exc.invalid_since / 1000, tz=now.tzinfo
                ),
            ).update(active=False)
        state = "pending" if exc.status in {429, 500, 503} else "failed"
    except (OSError, httpx.TransportError):
        state = "pending"
    except ValueError:
        state = "failed"
    RingDelivery.objects.filter(pk=delivery.pk, lease=lease).update(
        state=state,
        lease=None,
        retry_at=timezone.now() + timedelta(seconds=min(2 ** min(delivery.tries, 4), 10)),
    )
    return True
