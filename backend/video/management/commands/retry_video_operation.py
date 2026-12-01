from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from community import policy
from core.audit import record_event
from video import services
from video.models import VideoOperation, VideoRoom


class Command(BaseCommand):
    help = "Retry a failed provider operation after correcting its control integration."

    def add_arguments(self, parser):
        parser.add_argument("operation_id", type=UUID)

    def handle(self, *args, **options):
        with transaction.atomic(), policy.policy_lock():
            reference = (
                VideoOperation.objects.select_related("room")
                .filter(pk=options["operation_id"], status="failed")
                .first()
            )
            if reference is None:
                raise CommandError("No failed video operation matched.")
            services._session_model().objects.select_for_update().get(pk=reference.room.session_id)
            room = VideoRoom.objects.select_for_update().get(pk=reference.room_id)
            operation = VideoOperation.objects.select_for_update().get(pk=reference.pk)
            if room.locked_until and room.locked_until > timezone.now():
                raise CommandError("The room has an active provider operation; retry later.")
            operation.status = VideoOperation.Status.PENDING
            operation.attempts = 0
            operation.available_at = timezone.now()
            operation.last_error_code = ""
            operation.save(
                update_fields=[
                    "status",
                    "attempts",
                    "available_at",
                    "last_error_code",
                    "updated_at",
                ]
            )
            record_event(
                None, "video.operation.requeued", operation, {"reason_code": "privileged_cli"}
            )
        self.stdout.write(
            "Video operation requeued; eligibility will be checked again before delivery."
        )
