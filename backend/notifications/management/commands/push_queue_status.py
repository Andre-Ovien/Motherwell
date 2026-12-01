from django.core.management.base import BaseCommand
from django.db.models import Count

from notifications.models import PushDelivery


class Command(BaseCommand):
    help = "Show aggregate push operation states without device tokens or recipient data."

    def handle(self, **options):
        for row in (
            PushDelivery.objects.order_by("status", "last_error_code")
            .values("status", "last_error_code")
            .annotate(count=Count("id"))
        ):
            self.stdout.write(f"{row['status']} {row['last_error_code'] or '-'} {row['count']}")
