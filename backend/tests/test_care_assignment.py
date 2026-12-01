from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from accounts.models import CareAssignment, User
from core.models import AuditEvent


def user(email, role):
    return User.objects.create_user(
        email=email,
        password="Synthetic-tests-password-384!",
        role=role,
        email_verified_at=timezone.now(),
    )


@pytest.mark.django_db
def test_operator_assignment_is_idempotent_audited_and_revocable():
    admin = user("assignment-admin@example.test", User.Role.ADMIN)
    member = user("assignment-member@example.test", User.Role.MEMBER)
    staff = user("assignment-staff@example.test", User.Role.CARE)
    kwargs = {"actor": admin.email, "member": member.pk, "staff": staff.pk, "stdout": StringIO()}
    call_command("set_care_assignment", **kwargs)
    call_command("set_care_assignment", **kwargs)
    assert CareAssignment.objects.count() == 1
    assert AuditEvent.objects.filter(action="accounts.care_assignment.changed").count() == 1
    User.objects.filter(pk=staff.pk).update(is_active=False)
    call_command("set_care_assignment", inactive=True, **kwargs)
    assert CareAssignment.objects.get().is_active is False
    assert AuditEvent.objects.filter(action="accounts.care_assignment.changed").count() == 2


@pytest.mark.django_db
def test_unprivileged_operator_or_member_target_does_not_grant_access():
    admin = user("assignment-admin@example.test", User.Role.ADMIN)
    member = user("assignment-member@example.test", User.Role.MEMBER)
    care = user("assignment-care@example.test", User.Role.CARE)
    for actor, recipient in ((care, care), (admin, member)):
        with pytest.raises(CommandError):
            call_command(
                "set_care_assignment",
                actor=actor.email,
                member=member.pk,
                staff=recipient.pk,
                stdout=StringIO(),
            )
    assert not CareAssignment.objects.exists()
