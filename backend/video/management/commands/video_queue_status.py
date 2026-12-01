from django.core.management.base import BaseCommand
from django.db.models import Count

from video.models import VideoAdmission, VideoOperation, VideoRoom


class Command(BaseCommand):
    help = "Show aggregate video safety-enforcement health without participant details."

    def handle(self, *args, **options):
        self.stdout.write(
            f"revocations_pending={VideoAdmission.objects.filter(status='revoke_pending').count()}"
        )
        self.stdout.write(f"rooms_closing={VideoRoom.objects.filter(status='closing').count()}")
        for row in (
            VideoOperation.objects.values("action", "status")
            .annotate(total=Count("id"))
            .order_by("action", "status")
        ):
            self.stdout.write(f"action={row['action']} status={row['status']} total={row['total']}")
