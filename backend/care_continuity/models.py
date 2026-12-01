from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models import Q


class Offer(models.Model):
    """A provider's invitation. Its UUID also identifies the existing private room if supplied."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    assignment = models.ForeignKey("accounts.CareAssignment", on_delete=models.PROTECT)
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="+", on_delete=models.PROTECT
    )
    member = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="+", on_delete=models.PROTECT)
    request_id = models.UUIDField()
    mode = models.CharField(max_length=5, choices=[("audio", "Audio"), ("video", "Video")])
    status = models.CharField(max_length=12, default="ringing")
    created = models.DateTimeField()
    ring_until = models.DateTimeField()
    ended = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "request_id"], name="cc_provider_retry"),
            models.UniqueConstraint(
                fields=["member"], condition=Q(ended__isnull=True), name="cc_one_call_member"
            ),
            models.UniqueConstraint(
                fields=["provider"], condition=Q(ended__isnull=True), name="cc_one_call_provider"
            ),
        ]


class RecordingState(models.Model):
    id = models.UUIDField(primary_key=True)
    snapshot = models.JSONField()


class VoipDevice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    binding = models.UUIDField(default=uuid4, unique=True)
    token_digest = models.CharField(max_length=64, unique=True)
    sealed_token = models.BinaryField()
    registered = models.DateTimeField()
    active = models.BooleanField(default=True)


class RingDelivery(models.Model):
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE)
    device = models.ForeignKey(VoipDevice, on_delete=models.CASCADE)
    state = models.CharField(max_length=12, default="pending")
    lease = models.UUIDField(null=True)
    retry_at = models.DateTimeField()
    tries = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["offer", "device"], name="cc_unique_ring_device")
        ]


class SpaceReplay(models.Model):
    # Opaque session reference; the host application's session policy remains authoritative.
    session_id = models.UUIDField(primary_key=True)
    room = models.CharField(max_length=100, unique=True)
    recording_id = models.UUIDField(default=uuid4, unique=True)
    phase = models.CharField(max_length=12, default="enabled")
    egress_id = models.CharField(max_length=100, default="", blank=True)
    enabled_at = models.DateTimeField()
    started_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    bytes_stored = models.PositiveBigIntegerField(default=0)
    duration_ns = models.PositiveBigIntegerField(default=0)

    @property
    def object_key(self):
        return f"space-replays/{self.session_id.hex}/{self.recording_id.hex}.m4a"


class LocalCapture(models.Model):
    """Development recorder metadata. Files live outside the HTTP static tree."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    room = models.CharField(max_length=100, unique=True)
    object_key = models.CharField(max_length=160, unique=True)
    phase = models.CharField(max_length=12, default="queued")
    stop_requested = models.BooleanField(default=False)
    heartbeat = models.DateTimeField(auto_now_add=True)
    size = models.PositiveBigIntegerField(default=0)
    duration_ns = models.PositiveBigIntegerField(default=0)
