from django.core.management.base import BaseCommand
from django.db.models import Count, Exists, OuterRef, Q

from accounts.models import CareAssignment, User
from crisis.models import Concern


class Command(BaseCommand):
    help = "Show aggregate open concern/routing counts without member identifiers or evidence."

    def handle(self, *args, **options):
        eligible = CareAssignment.objects.filter(
            member_id=OuterRef("member_id"),
            is_active=True,
            staff__is_active=True,
            staff__email_verified_at__isnull=False,
            staff__role__in=[User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN],
        )
        rows = (
            Concern.objects.exclude(status=Concern.Status.CLOSED)
            .annotate(
                has_care=Exists(eligible),
                has_clinical=Exists(eligible.filter(staff__role=User.Role.CLINICAL)),
            )
            .values("status", "priority")
            .annotate(
                total=Count("id"),
                unstaffed=Count("id", filter=Q(has_care=False)),
                no_clinician=Count(
                    "id",
                    filter=(
                        Q(has_clinical=False)
                        & (Q(priority=Concern.Priority.URGENT) | Q(escalated_at__isnull=False))
                    ),
                ),
            )
            .order_by("status", "priority")
        )
        for row in rows:
            self.stdout.write(
                f"status={row['status']} priority={row['priority']} total={row['total']} "
                f"unstaffed={row['unstaffed']} no_clinician={row['no_clinician']}"
            )
