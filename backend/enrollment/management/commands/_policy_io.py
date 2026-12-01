from django.contrib.auth import get_user_model
from django.core.management.base import CommandError


def publisher(email):
    User = get_user_model()
    actor = User.objects.filter(
        email__iexact=email.strip(), role=User.Role.ADMIN, is_active=True
    ).first()
    if actor is None:
        raise CommandError("An active administrator must be named as the publishing actor.")
    return actor


def bounded_text(path, *, limit):
    try:
        with path.open(encoding="utf-8") as handle:
            text = handle.read(limit + 1)
    except (OSError, UnicodeError) as error:
        raise CommandError("Cannot read the UTF-8 input file.") from error
    if not text.strip() or len(text) > limit:
        raise CommandError(f"Input must contain 1 to {limit} characters.")
    return text
