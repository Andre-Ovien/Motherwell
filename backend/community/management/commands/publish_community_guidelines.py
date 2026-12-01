from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import APIException

from community.policy import STAFF_ROLES
from community.services import publish_guidelines
from core.publishing import get_publisher, read_bounded_utf8


class Command(BaseCommand):
    help = "Publish approved community guidelines using a trusted active moderator identity."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--revision", type=int, required=True)
        parser.add_argument("--title", required=True)
        parser.add_argument("--file", type=Path, required=True)

    def handle(self, *args, **options):
        actor = get_publisher(options["actor"], STAFF_ROLES)
        content = read_bounded_utf8(options["file"], limit=48 * 1024)
        try:
            row = publish_guidelines(
                actor=actor, version=options["revision"], title=options["title"], content=content
            )
        except APIException as error:
            raise CommandError(
                "Guidelines publication rejected; verify moderator access and revision."
            ) from error
        self.stdout.write(f"Published community guideline revision {row.version}.")
