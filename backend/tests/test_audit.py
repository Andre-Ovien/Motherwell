import pytest
from django.db import DatabaseError, transaction

from accounts.models import User
from core.audit import record_event
from core.models import AuditEvent


@pytest.mark.django_db
def test_database_blocks_audit_rewrite_and_deletion():
    user = User.objects.create_user(email="audit@example.test", password="Password-random-12345")
    event = record_event(user, "test.record_viewed", user)
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).update(action="tampered")
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).delete()
    assert AuditEvent.objects.get(pk=event.pk).action == "test.record_viewed"
