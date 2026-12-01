from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from accounts.models import User
from core.audit import record_event

from .models import ResourcePublication, SupportResource
from .serializers import PublicationInputSerializer


class PublicationConflict(APIException):
    status_code = 409
    default_detail = "Publish a higher resource revision."


class ResourcesUnavailable(APIException):
    status_code = 503
    default_detail = "No current reviewed resource publication is available for this country."
    default_code = "support_resources_unavailable"


@transaction.atomic
def publish_resources(*, actor, data):
    actor = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    if not actor.is_active or actor.email_verified_at is None or actor.role != User.Role.CLINICAL:
        raise PermissionDenied("Clinical approval is required to publish support resources.")
    serializer = PublicationInputSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    values = dict(serializer.validated_data)
    resources = values.pop("resources")
    now = timezone.now()
    if values["review_due_at"] <= now:
        raise ValidationError({"review_due_at": "A future review date is required."})
    with connection.cursor() as cursor:
        # One initial market; a stable policy lock serializes publication only.
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [1297569104, 1])
    if ResourcePublication.objects.filter(
        country=values["country"], version__gte=values["version"]
    ).exists():
        raise PublicationConflict()
    publication = ResourcePublication.objects.create(**values, approved_by=actor)
    SupportResource.objects.bulk_create(
        [SupportResource(publication=publication, **row) for row in resources]
    )
    ResourcePublication.objects.filter(country=publication.country, is_current=True).update(
        is_current=False
    )
    publication.published_at = now
    publication.is_current = True
    publication.save(update_fields=["published_at", "is_current", "updated_at"])
    record_event(
        actor, "support.resources.published", publication, {"version": publication.version}
    )
    return publication


def current_publication(country):
    publication = ResourcePublication.objects.filter(
        country=country,
        is_current=True,
        published_at__isnull=False,
        review_due_at__gt=timezone.now(),
    ).first()
    if publication is None:
        raise ResourcesUnavailable()
    return publication
