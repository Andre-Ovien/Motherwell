from django.core.management.base import BaseCommand, CommandError

from accounts.services import cleanup_expired_auth


class Command(BaseCommand):
    help = "Delete expired authentication rows and redact expired verification payloads in bounded batches."

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=1000)
        parser.add_argument("--max-batches", type=int, default=10)

    def handle(self, *args, **options):
        batch_size, max_batches = options["batch_size"], options["max_batches"]
        if not 1 <= batch_size <= 10000 or not 1 <= max_batches <= 1000:
            raise CommandError("Batch size must be 1..10000 and max batches 1..1000.")
        total = 0
        for _ in range(max_batches):
            processed = cleanup_expired_auth(batch_size=batch_size)
            total += processed
            if processed == 0:
                break
        self.stdout.write(
            f"Processed {total} records (expired authentication rows deleted or verification payloads redacted)."
        )
