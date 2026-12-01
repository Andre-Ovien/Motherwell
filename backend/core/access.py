from django.contrib.auth import get_user_model
from django.db import DatabaseError, connection, transaction
from rest_framework.exceptions import APIException, ValidationError


class RecipientBusy(APIException):
    status_code = 409
    default_detail = "The account is changing. Retry the action."
    default_code = "recipient_busy"


def lock_user_eligibility(user_id, *, error_field="assigned_to"):
    """Hold a nonblocking shared lock while checking current account eligibility."""
    if not connection.in_atomic_block:
        raise RuntimeError("Recipient locking requires an atomic transaction.")
    User = get_user_model()
    table = connection.ops.quote_name(User._meta.db_table)
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(f"SELECT id FROM {table} WHERE id = %s FOR SHARE NOWAIT", [user_id])
            exists = cursor.fetchone() is not None
    except DatabaseError as error:
        if getattr(error.__cause__, "sqlstate", None) == "55P03":
            raise RecipientBusy() from None
        raise
    if not exists:
        raise ValidationError({error_field: "Select an eligible account."})
    return User.objects.only("id", "role", "is_active", "email_verified_at").get(pk=user_id)


def lock_staff_recipient(member_id, recipient_id, allowed_roles):
    """Freeze recipient eligibility; callers lock assignment rows in sorted order."""
    recipient = lock_user_eligibility(recipient_id)
    if (
        not recipient.is_active
        or recipient.email_verified_at is None
        or recipient.role not in allowed_roles
        or recipient.pk == member_id
    ):
        raise ValidationError(
            {"assigned_to": "Select an eligible staff member assigned to this member."}
        )
    return recipient


def visible_member_ids(user):
    User = get_user_model()
    if not user or not user.is_active:
        return User.objects.none().values("pk")
    if user.role == User.Role.MEMBER:
        return User.objects.filter(pk=user.pk).values("pk")
    # Administrative status alone grants no access to protected member records.
    return User.objects.filter(
        role=User.Role.MEMBER, staff_assignments__staff=user, staff_assignments__is_active=True
    ).values("pk")
