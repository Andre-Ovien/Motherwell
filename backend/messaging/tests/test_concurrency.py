import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.models import OutboxEvent
from messaging.models import Conversation, Message
from messaging.services import create_message, transition_conversation


@skipUnlessDBFeature("has_select_for_update")
class MessagingConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("Concurrency guarantees require PostgreSQL.")
        self.member = User.objects.create_user(
            email="race-member@example.test", password="Test-only-strong-pass-384!"
        )
        self.staff = User.objects.create_user(
            email="race-care@example.test",
            password="Test-only-strong-pass-384!",
            role=User.Role.CARE,
            is_staff=True,
        )
        CareAssignment.objects.create(member=self.member, staff=self.staff, is_active=True)
        self.conversation = Conversation.objects.create(
            member=self.member, category="general", last_message_at=timezone.now()
        )

    def _race(self, *functions):
        barrier = Barrier(len(functions))

        def run(function):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                try:
                    function()
                    return "ok"
                except APIException as exc:
                    return exc.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(functions)) as executor:
            return list(executor.map(run, functions))

    def test_two_staff_updates_with_same_version_have_one_winner(self):
        def resolve():
            transition_conversation(
                actor=User.objects.get(pk=self.staff.pk),
                conversation_id=self.conversation.pk,
                version=1,
                action="resolve",
            )

        results = self._race(resolve, resolve)
        self.assertCountEqual(results, ["ok", 409])
        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.version, 2)
        self.assertEqual(self.conversation.status, "resolved")

    def test_reply_and_resolution_are_serialized(self):
        def reply():
            create_message(
                actor=User.objects.get(pk=self.member.pk),
                conversation_id=self.conversation.pk,
                body="Member update",
            )

        def resolve():
            transition_conversation(
                actor=User.objects.get(pk=self.staff.pk),
                conversation_id=self.conversation.pk,
                version=1,
                action="resolve",
            )

        results = self._race(reply, resolve)
        self.assertCountEqual(results, ["ok", 409])
        self.conversation.refresh_from_db()
        # The lock winner defines the outcome. A reply cannot slip into a
        # conversation that was already resolved in the other transaction.
        if self.conversation.status == "resolved":
            self.assertEqual(Message.objects.filter(conversation=self.conversation).count(), 0)
        else:
            self.assertEqual(self.conversation.version, 2)
            self.assertEqual(Message.objects.filter(conversation=self.conversation).count(), 1)

    def test_same_idempotency_key_concurrent_replies_commit_one_message(self):
        key = str(uuid.uuid4())
        responses = []

        def reply():
            client = APIClient()
            client.force_authenticate(User.objects.get(pk=self.member.pk))
            response = client.post(
                reverse("messaging:message-list", kwargs={"conversation_id": self.conversation.pk}),
                {"body": "One committed reply"},
                format="json",
                HTTP_IDEMPOTENCY_KEY=key,
            )
            self.assertEqual(response.status_code, 201, response.data)
            responses.append(response.data)

        self.assertEqual(self._race(reply, reply), ["ok", "ok"])
        self.assertEqual(responses[0], responses[1])
        self.assertEqual(Message.objects.filter(conversation=self.conversation).count(), 1)
        self.assertEqual(OutboxEvent.objects.filter(topic="messaging.message_created").count(), 1)
