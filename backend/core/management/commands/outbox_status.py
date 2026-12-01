from django.core.management.base import BaseCommand
from django.db.models import Count

from core.models import OutboxEvent


class Command(BaseCommand):
    help = "Show aggregate outbox health without exposing notification contents."

    def handle(self, *args, **options):
        for group in (
            OutboxEvent.objects.filter(delivered_at__isnull=True)
            .values("topic", "last_error_code")
            .annotate(count=Count("id"))
            .order_by("topic", "last_error_code")
        ):
            self.stdout.write(
                f"{group['topic']} {group['last_error_code'] or 'pending'} {group['count']}"
            )
