from io import BytesIO
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from rest_framework.exceptions import APIException

from accounts.models import User
from core.parsers import BoundedObjectJSONParser
from core.publishing import get_publisher, read_bounded_utf8
from wellness.models import CheckInTemplate
from wellness.services import publish_template


class Command(BaseCommand):
    help = "Publish a clinically approved, immutable check-in template without seeding care policy."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--revision", type=int, required=True)
        parser.add_argument("--title", required=True)
        parser.add_argument("--file", type=Path, required=True)

    def handle(self, *args, **options):
        actor = get_publisher(options["actor"], [User.Role.CLINICAL])
        try:
            raw = read_bounded_utf8(options["file"], limit=64_000)
            definition = BoundedObjectJSONParser().parse(BytesIO(raw.encode()))
            if set(definition) != {"questions", "flag_rules"}:
                raise ValueError()
            with transaction.atomic():
                template = CheckInTemplate(
                    version=options["revision"], title=options["title"], **definition
                )
                template.full_clean()
                template.save()
                publish_template(template.pk, actor=actor)
        except (
            OSError,
            UnicodeError,
            ValueError,
            RecursionError,
            ValidationError,
            IntegrityError,
            APIException,
        ) as error:
            raise CommandError(
                "Check-in publication failed; verify the revision and approved form/rule definitions."
            ) from error
        self.stdout.write(self.style.SUCCESS(f"Published check-in template {template.pk}."))
