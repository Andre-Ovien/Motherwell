from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import APIException

from accounts.models import User
from community.services import set_moderator
from core.publishing import get_publisher


class Command(BaseCommand):
    help = "Grant or revoke explicit community moderation from a trusted administrator terminal."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--user", required=True, type=UUID)
        parser.add_argument("--inactive", action="store_true")

    def handle(self, *args, **options):
        actor = get_publisher(options["actor"], [User.Role.ADMIN])
        try:
            _, changed = set_moderator(
                actor=actor, user_id=options["user"], is_active=not options["inactive"]
            )
        except APIException as error:
            raise CommandError(
                "Moderator change rejected; verify account eligibility or retry a busy account."
            ) from error
        self.stdout.write("Moderator grant updated." if changed else "No moderator change.")
