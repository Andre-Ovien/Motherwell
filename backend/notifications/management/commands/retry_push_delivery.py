from django.core.management.base import BaseCommand, CommandError

from notifications.delivery import retry_failed
from notifications.models import PushDelivery


class Command(BaseCommand):
    help = "Retry a corrected failed push operation; current access is rechecked before sending."

    def add_arguments(self, parser):
        parser.add_argument("delivery_id", type=str)

    def handle(self, **options):
        try:
            retry_failed(options["delivery_id"])
        except (PushDelivery.DoesNotExist, ValueError) as error:
            raise CommandError("Use the UUID of a failed push operation.") from error
        self.stdout.write("Push operation queued for eligibility recheck.")
