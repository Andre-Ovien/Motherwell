from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from core.models import OutboxEvent


class Command(BaseCommand):
    help = "Requeue one failed event after correcting its delivery integration."

    def add_arguments(self, parser):
        parser.add_argument("event_id", type=UUID)

    def handle(self, *args, **options):
        changed = OutboxEvent.objects.filter(
            pk=options["event_id"], failed_at__isnull=False, delivered_at__isnull=True
        ).update(
            failed_at=None,
            locked_until=None,
            lease_id=None,
            attempts=0,
            available_at=timezone.now(),
            last_error_code="",
        )
        if not changed:
            raise CommandError("No failed, undelivered event matched.")
        self.stdout.write("Event requeued.")
