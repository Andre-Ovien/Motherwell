import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from core.tasks import dispatch_outbox


class Command(BaseCommand):
    help = "Run bounded outbox batches for explicit local development only."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        if not getattr(settings, "LOCAL_DEVELOPMENT", False):
            raise CommandError("This command is restricted to local development.")
        self.stdout.write("Local outbox delivery is running. Stop with Ctrl-C.")
        try:
            while True:
                dispatch_outbox.run()
                if options["once"]:
                    return
                time.sleep(1)
        except KeyboardInterrupt:
            self.stdout.write("Local outbox delivery stopped.")
        finally:
            connections.close_all()
