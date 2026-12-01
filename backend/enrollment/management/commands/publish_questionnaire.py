import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from enrollment.exceptions import EnrollmentConflict
from enrollment.models import EnrollmentQuestionnaire
from enrollment.services import publish_questionnaire

from ._policy_io import bounded_text, publisher


class Command(BaseCommand):
    help = "Publish an explicitly approved enrollment questionnaire as an immutable version."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--revision", type=int, required=True)
        parser.add_argument("--title", required=True)
        parser.add_argument("--file", type=Path, required=True)

    def handle(self, *args, **options):
        actor = publisher(options["actor"])
        text = bounded_text(options["file"], limit=64_000)
        try:
            questions = json.loads(text)
        except (ValueError, RecursionError) as error:
            raise CommandError("The questionnaire must be valid bounded JSON.") from error
        try:
            with transaction.atomic():
                questionnaire = EnrollmentQuestionnaire(
                    version=options["revision"],
                    title=options["title"],
                    questions=questions,
                )
                questionnaire.full_clean()
                questionnaire.save()
                publish_questionnaire(questionnaire.pk, actor=actor)
        except (ValidationError, IntegrityError, EnrollmentConflict) as error:
            raise CommandError(
                "Questionnaire publication failed: check the version and question definitions."
            ) from error
        self.stdout.write(self.style.SUCCESS(f"Published questionnaire {questionnaire.pk}."))
