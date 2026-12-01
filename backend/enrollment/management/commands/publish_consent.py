from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from enrollment.exceptions import EnrollmentConflict
from enrollment.models import ConsentDocument
from enrollment.services import publish_consent

from ._policy_io import bounded_text, publisher


class Command(BaseCommand):
    help = "Publish an explicitly approved consent text as a new immutable version."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--key", required=True)
        parser.add_argument("--revision", type=int, required=True)
        parser.add_argument("--title", required=True)
        parser.add_argument("--file", type=Path, required=True)
        parser.add_argument("--optional", action="store_true")

    def handle(self, *args, **options):
        actor = publisher(options["actor"])
        content = bounded_text(options["file"], limit=100_000)
        try:
            with transaction.atomic():
                document = ConsentDocument(
                    document_key=options["key"],
                    version=options["revision"],
                    title=options["title"],
                    content=content,
                    is_required=not options["optional"],
                )
                document.full_clean(exclude=["content_sha256"])
                document.save()
                publish_consent(document.pk, actor=actor)
        except (ValidationError, IntegrityError, EnrollmentConflict) as error:
            raise CommandError(
                "Consent publication failed: check the key, version and approved content."
            ) from error
        self.stdout.write(self.style.SUCCESS(f"Published consent document {document.pk}."))
