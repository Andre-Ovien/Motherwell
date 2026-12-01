from django.contrib.auth import get_user_model
from django.core.management.base import CommandError


def get_publisher(email, roles, *, require_verified=True):
    query = get_user_model().objects.filter(
        email=email.strip().lower(), is_active=True, role__in=roles
    )
    if require_verified:
        query = query.filter(email_verified_at__isnull=False)
    actor = query.first()
    if actor is None:
        raise CommandError("An active, verified publisher with the required role must be named.")
    return actor


def read_bounded_utf8(path, *, limit):
    try:
        with path.open(encoding="utf-8") as handle:
            text = handle.read(limit + 1)
    except (OSError, UnicodeError) as error:
        raise CommandError("Cannot read the UTF-8 input file.") from error
    if not text.strip() or len(text) > limit:
        raise CommandError(f"Input must contain 1 to {limit} characters.")
    return text
