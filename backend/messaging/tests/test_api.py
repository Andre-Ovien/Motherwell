import uuid

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.models import AuditEvent, OutboxEvent
from messaging.models import Conversation, Message


class MessagingAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = User.objects.create_user(
            email="member@example.test", password="Test-only-strong-pass-384!"
        )
        cls.other_member = User.objects.create_user(
            email="other@example.test", password="Test-only-strong-pass-384!"
        )
        cls.staff = User.objects.create_user(
            email="care@example.test",
            password="Test-only-strong-pass-384!",
            role=User.Role.CARE,
            is_staff=True,
        )
        cls.other_staff = User.objects.create_user(
            email="other-care@example.test",
            password="Test-only-strong-pass-384!",
            role=User.Role.CARE,
            is_staff=True,
        )
        CareAssignment.objects.create(member=cls.member, staff=cls.staff, is_active=True)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.member)

    def post(self, name, data, *, key=None, **kwargs):
        return self.client.post(
            reverse(f"messaging:{name}", kwargs=kwargs),
            data,
            format="json",
            HTTP_IDEMPOTENCY_KEY=key or str(uuid.uuid4()),
        )

    def create_conversation(self, *, key=None, **extra):
        data = {"category": "general", "body": "Can I ask about the program?", **extra}
        response = self.post("conversation-list", data, key=key)
        self.assertEqual(response.status_code, 201, response.data)
        return Conversation.objects.get(pk=response.data["id"])

    def test_create_and_replay_do_not_duplicate_conversation_message_or_events(self):
        key = str(uuid.uuid4())
        first = self.post("conversation-list", {"category": "general", "body": "Hello"}, key=key)
        second = self.post("conversation-list", {"category": "general", "body": "Hello"}, key=key)
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(second.status_code, 201, second.data)
        self.assertEqual(first.data, second.data)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 1)
        self.assertEqual(OutboxEvent.objects.filter(topic="messaging.message_created").count(), 1)
        self.assertEqual(
            AuditEvent.objects.filter(action="messaging.conversation_created").count(), 1
        )

    def test_key_reuse_with_different_payload_conflicts(self):
        key = str(uuid.uuid4())
        self.post("conversation-list", {"category": "general", "body": "Hello"}, key=key)
        response = self.post(
            "conversation-list", {"category": "general", "body": "Different"}, key=key
        )
        self.assertEqual(response.status_code, 409, response.data)
        self.assertEqual(Message.objects.count(), 1)

    def test_missing_idempotency_key_is_rejected(self):
        response = self.client.post(
            reverse("messaging:conversation-list"),
            {"category": "general", "body": "Hello"},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(Conversation.objects.exists())

    def test_privilege_bearing_and_unknown_fields_are_rejected(self):
        for extra in (
            {"member_id": str(self.other_member.pk)},
            {"assigned_to": str(self.staff.pk)},
            {"status": "resolved"},
        ):
            response = self.post(
                "conversation-list", {"category": "general", "body": "Hello", **extra}
            )
            self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(Conversation.objects.exists())

    def test_blank_and_oversized_messages_are_rejected(self):
        for body in ("   ", "x" * (Message.MAX_BODY_LENGTH + 1)):
            response = self.post("conversation-list", {"category": "general", "body": body})
            self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(Message.objects.exists())

    def test_cross_member_detail_and_history_do_not_leak(self):
        conversation = self.create_conversation()
        self.client.force_authenticate(self.other_member)
        response = self.client.get(
            reverse("messaging:conversation-detail", kwargs={"pk": conversation.pk})
        )
        self.assertEqual(response.status_code, 404)
        response = self.client.get(
            reverse("messaging:message-list", kwargs={"conversation_id": conversation.pk})
        )
        self.assertEqual(response.status_code, 404)
        response = self.client.get(reverse("messaging:conversation-list"))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["results"], [])

    def test_staff_sees_only_members_with_current_care_assignment(self):
        conversation = self.create_conversation()
        self.client.force_authenticate(self.staff)
        response = self.client.get(reverse("messaging:conversation-list"))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["id"] for row in response.data["results"]], [str(conversation.pk)])
        self.client.force_authenticate(self.other_staff)
        response = self.client.get(reverse("messaging:conversation-list"))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["results"], [])

    def test_staff_cannot_start_member_conversation(self):
        self.client.force_authenticate(self.staff)
        response = self.post("conversation-list", {"category": "general", "body": "Hello"})
        self.assertEqual(response.status_code, 403, response.data)

    def test_message_sender_is_server_assigned_and_replay_is_deduplicated(self):
        conversation = self.create_conversation()
        key = str(uuid.uuid4())
        first = self.post(
            "message-list", {"body": "Second message"}, key=key, conversation_id=conversation.pk
        )
        second = self.post(
            "message-list", {"body": "Second message"}, key=key, conversation_id=conversation.pk
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(second.data, first.data)
        self.assertEqual(first.data["sender_id"], str(self.member.pk))
        self.assertEqual(Message.objects.filter(conversation=conversation).count(), 2)
        conversation.refresh_from_db()
        self.assertEqual(conversation.version, 2)
        response = self.post(
            "message-list",
            {"body": "Fake sender", "sender_id": str(self.staff.pk)},
            conversation_id=conversation.pk,
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_revoked_assignment_cannot_replay_a_cached_message_response(self):
        conversation = self.create_conversation()
        self.client.force_authenticate(self.staff)
        key = str(uuid.uuid4())
        data = {"body": "Care reply"}
        first = self.post("message-list", data, key=key, conversation_id=conversation.pk)
        self.assertEqual(first.status_code, 201, first.data)
        CareAssignment.objects.filter(member=self.member, staff=self.staff).update(is_active=False)
        replay = self.post("message-list", data, key=key, conversation_id=conversation.pk)
        self.assertEqual(replay.status_code, 404, replay.data)

    def test_resolve_rejects_reply_and_requires_explicit_staff_reopen(self):
        conversation = self.create_conversation()
        self.client.force_authenticate(self.staff)
        response = self.post(
            "conversation-transition", {"version": 1, "action": "resolve"}, pk=conversation.pk
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.client.force_authenticate(self.member)
        response = self.post(
            "message-list", {"body": "After resolve"}, conversation_id=conversation.pk
        )
        self.assertEqual(response.status_code, 409, response.data)
        response = self.post(
            "conversation-transition", {"version": 2, "action": "reopen"}, pk=conversation.pk
        )
        self.assertEqual(response.status_code, 403, response.data)
        self.client.force_authenticate(self.staff)
        response = self.post(
            "conversation-transition", {"version": 2, "action": "reopen"}, pk=conversation.pk
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "open")

    def test_stale_staff_transition_does_not_overwrite_new_message(self):
        conversation = self.create_conversation()
        response = self.post(
            "message-list", {"body": "New information"}, conversation_id=conversation.pk
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.client.force_authenticate(self.staff)
        response = self.post(
            "conversation-transition", {"version": 1, "action": "resolve"}, pk=conversation.pk
        )
        self.assertEqual(response.status_code, 409, response.data)
        conversation.refresh_from_db()
        self.assertEqual(conversation.status, "open")
        self.assertEqual(conversation.version, 2)

    def test_assignment_target_must_be_current_care_staff_for_member(self):
        conversation = self.create_conversation()
        self.client.force_authenticate(self.staff)
        response = self.post(
            "conversation-transition",
            {"version": 1, "action": "assign", "assigned_to": str(self.other_staff.pk)},
            pk=conversation.pk,
        )
        self.assertEqual(response.status_code, 400, response.data)
        CareAssignment.objects.create(member=self.member, staff=self.other_staff, is_active=True)
        response = self.post(
            "conversation-transition",
            {"version": 1, "action": "assign", "assigned_to": str(self.other_staff.pk)},
            pk=conversation.pk,
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["assigned_to_id"], str(self.other_staff.pk))

    def test_urgent_category_is_flagged_without_clinical_diagnosis(self):
        conversation = self.create_conversation(category="urgent")
        self.assertTrue(conversation.flagged)
        self.assertEqual(conversation.status, Conversation.Status.OPEN)

    def test_list_is_paginated_and_does_not_embed_history(self):
        Conversation.objects.bulk_create(
            [
                Conversation(member=self.member, category="general", last_message_at=timezone.now())
                for _ in range(40)
            ]
        )
        response = self.client.get(reverse("messaging:conversation-list"))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertLessEqual(len(response.data["results"]), 25)
        self.assertIsNotNone(response.data["next"])
        self.assertNotIn("messages", response.data["results"][0])

    def test_list_query_count_does_not_grow_per_conversation(self):
        self.create_conversation()
        with CaptureQueriesContext(connection) as small:
            response = self.client.get(reverse("messaging:conversation-list"))
        self.assertEqual(response.status_code, 200, response.data)
        Conversation.objects.bulk_create(
            [
                Conversation(
                    member=self.member,
                    category="general",
                    assigned_to=self.staff,
                    last_message_at=timezone.now(),
                )
                for _ in range(15)
            ]
        )
        with CaptureQueriesContext(connection) as large:
            response = self.client.get(reverse("messaging:conversation-list"))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertLessEqual(len(large), len(small) + 1)

    def test_message_query_count_does_not_grow_per_sender_or_message(self):
        conversation = self.create_conversation()
        url = reverse("messaging:message-list", kwargs={"conversation_id": conversation.pk})
        with CaptureQueriesContext(connection) as small:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        Message.objects.bulk_create(
            [
                Message(
                    conversation=conversation,
                    sender=self.staff if index % 2 else self.member,
                    body="History",
                )
                for index in range(15)
            ]
        )
        with CaptureQueriesContext(connection) as large:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertLessEqual(len(large), len(small) + 1)
