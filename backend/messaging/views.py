from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.audit import record_event
from core.idempotency import idempotent
from core.permissions import IsCareStaff, IsMember
from messaging import services
from messaging.models import Conversation, Message
from messaging.serializers import (
    ConversationSerializer,
    CreateConversationSerializer,
    CreateMessageSerializer,
    MemberFollowUpInputSerializer,
    MessageSerializer,
    TransitionSerializer,
)

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key",
    str,
    OpenApiParameter.HEADER,
    required=True,
    description="Unique 8-200 character key per logical write. Reuse only with the same request.",
)


class MemberFollowUpCreateView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated, IsCareStaff]
    serializer_class = MemberFollowUpInputSerializer
    http_method_names = ["post", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method == "POST":
            services.require_legacy_message_writes()

    def check_idempotency_access(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.lock_member_follow_up_access(request.user, serializer.validated_data["member_id"])

    @extend_schema(
        request=MemberFollowUpInputSerializer,
        responses={200: ConversationSerializer, 201: ConversationSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("messaging.member_follow_up.create")
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation, created = services.request_member_follow_up(
            actor=request.user, **serializer.validated_data
        )
        return Response(ConversationSerializer(conversation).data, status=201 if created else 200)


def _filter_choices(queryset, query_params):
    for field, choices in (
        ("status", Conversation.Status.values),
        ("category", Conversation.Category.values),
    ):
        value = query_params.get(field)
        if value is not None:
            if value not in choices:
                raise ValidationError({field: "Invalid filter value."})
            queryset = queryset.filter(**{field: value})
    return queryset


class ConversationListCreateView(generics.ListCreateAPIView):
    serializer_class = ConversationSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method == "POST":
            services.require_legacy_message_writes()

    def get_permissions(self):
        classes = (
            [IsAuthenticated, IsMember]
            if self.request.method == "POST"
            else self.permission_classes
        )
        return [permission() for permission in classes]

    def get_queryset(self):
        return _filter_choices(
            services.visible_conversations(self.request.user), self.request.query_params
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(actor=request.user, action="messaging.inbox_viewed", target=request.user)
        return response

    @extend_schema(
        request=CreateConversationSerializer,
        responses={201: ConversationSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("messaging.conversation.create")
    def post(self, request, *args, **kwargs):
        serializer = CreateConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = services.create_conversation(actor=request.user, **serializer.validated_data)
        return Response(ConversationSerializer(conversation).data, status=status.HTTP_201_CREATED)


class ConversationDetailView(generics.RetrieveAPIView):
    serializer_class = ConversationSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        return services.visible_conversations(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        conversation = self.get_object()
        record_event(
            actor=request.user, action="messaging.conversation_viewed", target=conversation
        )
        return Response(self.get_serializer(conversation).data)


class MessageListCreateView(generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        # Runs before idempotent replay as well as before a new mutation.
        # Cached responses must not outlive a member's current authorization.
        self.conversation = get_object_or_404(
            services.visible_conversations(request.user), pk=kwargs["conversation_id"]
        )
        if request.method == "POST":
            services.require_legacy_message_writes()

    def check_idempotency_access(self, request, *args, **kwargs):
        self.conversation = services.lock_conversation_access(
            request.user, kwargs["conversation_id"]
        )

    def get_queryset(self):
        return Message.objects.filter(conversation_id=self.conversation.pk)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # Audit only the accessed conversation identifier, never message text.
        record_event(
            actor=request.user, action="messaging.messages_viewed", target=self.conversation
        )
        return response

    @extend_schema(
        request=CreateMessageSerializer,
        responses={201: MessageSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("messaging.message.create")
    def post(self, request, *args, **kwargs):
        serializer = CreateMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = services.create_message(
            actor=request.user,
            conversation_id=kwargs["conversation_id"],
            **serializer.validated_data,
        )
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


class ConversationTransitionView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated, IsCareStaff]
    serializer_class = TransitionSerializer
    http_method_names = ["post", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        get_object_or_404(services.visible_conversations(request.user), pk=kwargs["pk"])

    def check_idempotency_access(self, request, *args, **kwargs):
        services.lock_conversation_access(request.user, kwargs["pk"])

    @extend_schema(
        request=TransitionSerializer,
        responses={200: ConversationSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("messaging.conversation.transition")
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = services.transition_conversation(
            actor=request.user,
            conversation_id=kwargs["pk"],
            **serializer.validated_data,
        )
        return Response(ConversationSerializer(conversation).data)
