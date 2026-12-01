from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.exceptions import APIException

from accounts.models import CareAssignment, User
from core.access import lock_user_eligibility
from core.audit import record_event
from core.publishing import get_publisher


class Command(BaseCommand):
    help = "Activate or revoke member-care access from a trusted administrator terminal."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--member", required=True, type=UUID)
        parser.add_argument("--staff", required=True, type=UUID)
        parser.add_argument("--inactive", action="store_true")

    def handle(self, *args, **options):
        actor = get_publisher(options["actor"], [User.Role.ADMIN])
        try:
            with transaction.atomic():
                ids = {actor.pk, options["member"], options["staff"]}
                users = {
                    key: lock_user_eligibility(key, error_field="account") for key in sorted(ids)
                }
                actor = users[actor.pk]
                member = users[options["member"]]
                staff = users[options["staff"]]
                if (
                    actor.role != User.Role.ADMIN
                    or not actor.is_active
                    or actor.email_verified_at is None
                ):
                    raise CommandError("An active verified administrator is required.")
                desired = not options["inactive"]
                if desired and (
                    not member.is_active
                    or member.email_verified_at is None
                    or member.role != User.Role.MEMBER
                    or not staff.is_active
                    or staff.email_verified_at is None
                    or staff.role not in {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}
                    or member.pk == staff.pk
                ):
                    raise CommandError(
                        "Activate access only between an eligible member and eligible staff account."
                    )
                row = (
                    CareAssignment.objects.select_for_update()
                    .filter(member=member, staff=staff)
                    .first()
                )
                created = False
                if row is None:
                    if not desired:
                        self.stdout.write("No assignment change.")
                        return
                    row, created = CareAssignment.objects.get_or_create(
                        member=member, staff=staff, defaults={"is_active": True}
                    )
                    if not created:
                        row = CareAssignment.objects.select_for_update().get(pk=row.pk)
                changed = created or row.is_active != desired
                if not created and changed:
                    row.is_active = desired
                    row.save(update_fields=["is_active", "updated_at"])
                if changed:
                    record_event(
                        actor,
                        "accounts.care_assignment.changed",
                        row,
                        {
                            "member_id": str(member.pk),
                            "assigned_to": str(staff.pk),
                            "status": "active" if desired else "inactive",
                            "reason_code": "privileged_cli",
                        },
                    )
        except APIException as error:
            raise CommandError(
                "Assignment change rejected; verify account eligibility or retry a busy account."
            ) from error
        self.stdout.write("Assignment updated." if changed else "No assignment change.")
