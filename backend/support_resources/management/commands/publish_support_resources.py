from io import BytesIO
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import APIException

from accounts.models import User
from core.parsers import BoundedObjectJSONParser
from core.publishing import get_publisher, read_bounded_utf8
from support_resources.services import publish_resources


class Command(BaseCommand):
    help = "Publish a clinically approved resource bundle from a trusted terminal."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--file", type=Path, required=True)

    def handle(self, *args, **options):
        actor = get_publisher(options["actor"], [User.Role.CLINICAL])
        try:
            data = BoundedObjectJSONParser().parse(
                BytesIO(read_bounded_utf8(options["file"], limit=64 * 1024).encode())
            )
            publication = publish_resources(actor=actor, data=data)
        except (ValueError, RecursionError, APIException) as error:
            raise CommandError(
                "Resource publication failed; check the approved bundle and revision."
            ) from error
        self.stdout.write(f"Published support resource revision {publication.version}.")
