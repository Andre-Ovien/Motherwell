import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("accounts", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="RecordingState",
            fields=[
                ("id", models.UUIDField(primary_key=True, serialize=False)),
                ("snapshot", models.JSONField()),
            ],
        ),
        migrations.CreateModel(
            name="SpaceReplay",
            fields=[
                ("session_id", models.UUIDField(primary_key=True, serialize=False)),
                ("room", models.CharField(max_length=100, unique=True)),
                ("recording_id", models.UUIDField(default=uuid.uuid4, unique=True)),
                ("phase", models.CharField(default="enabled", max_length=12)),
                ("egress_id", models.CharField(blank=True, default="", max_length=100)),
                ("enabled_at", models.DateTimeField()),
                ("started_at", models.DateTimeField(null=True)),
                ("completed_at", models.DateTimeField(null=True)),
                ("bytes_stored", models.PositiveBigIntegerField(default=0)),
                ("duration_ns", models.PositiveBigIntegerField(default=0)),
            ],
        ),
        migrations.CreateModel(
            name="Offer",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("request_id", models.UUIDField()),
                (
                    "mode",
                    models.CharField(
                        choices=[("audio", "Audio"), ("video", "Video")], max_length=5
                    ),
                ),
                ("status", models.CharField(default="ringing", max_length=12)),
                ("created", models.DateTimeField()),
                ("ring_until", models.DateTimeField()),
                ("ended", models.DateTimeField(null=True)),
                (
                    "assignment",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, to="accounts.careassignment"
                    ),
                ),
                (
                    "member",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "provider",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="VoipDevice",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("binding", models.UUIDField(default=uuid.uuid4, unique=True)),
                ("token_digest", models.CharField(max_length=64, unique=True)),
                ("sealed_token", models.BinaryField()),
                ("registered", models.DateTimeField()),
                ("active", models.BooleanField(default=True)),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="RingDelivery",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("state", models.CharField(default="pending", max_length=12)),
                ("lease", models.UUIDField(null=True)),
                ("retry_at", models.DateTimeField()),
                ("tries", models.PositiveSmallIntegerField(default=0)),
                (
                    "offer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="care_continuity.offer"
                    ),
                ),
                (
                    "device",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="care_continuity.voipdevice"
                    ),
                ),
            ],
        ),
        migrations.AddConstraint(
            model_name="offer",
            constraint=models.UniqueConstraint(
                fields=("provider", "request_id"), name="cc_provider_retry"
            ),
        ),
        migrations.AddConstraint(
            model_name="offer",
            constraint=models.UniqueConstraint(
                condition=models.Q(("ended__isnull", True)),
                fields=("member",),
                name="cc_one_call_member",
            ),
        ),
        migrations.AddConstraint(
            model_name="offer",
            constraint=models.UniqueConstraint(
                condition=models.Q(("ended__isnull", True)),
                fields=("provider",),
                name="cc_one_call_provider",
            ),
        ),
        migrations.AddConstraint(
            model_name="ringdelivery",
            constraint=models.UniqueConstraint(
                fields=("offer", "device"), name="cc_unique_ring_device"
            ),
        ),
    ]
