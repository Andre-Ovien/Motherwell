import json
from hmac import compare_digest

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from drf_spectacular.utils import OpenApiParameter, PolymorphicProxySerializer, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import BearerAuthentication
from community_sessions.models import CommunitySession
from core.permissions import IsMember
from staff_dashboard.messages_delegation import browser_binding, issue_browser_delegation
from staff_dashboard.messaging import _protected

from .care_calls import calls_action, claimed_assignment


class ConversationCallSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    mode = serializers.ChoiceField(choices=CommunitySession.MediaMode.choices)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    scheduled = serializers.BooleanField()
    creator_id = serializers.UUIDField()


class ConversationCallListSerializer(serializers.Serializer):
    calls = ConversationCallSerializer(many=True)


class CreateConversationCallInput(serializers.Serializer):
    action = serializers.ChoiceField(choices=["create"])
    mode = serializers.ChoiceField(choices=CommunitySession.MediaMode.choices)


class ExistingConversationCallInput(serializers.Serializer):
    action = serializers.ChoiceField(choices=["join", "notice", "heard", "check", "end"])
    call_id = serializers.UUIDField()


class ConversationCallActionResultSerializer(ConversationCallSerializer):
    state = serializers.CharField(
        required=False, help_text="Current media state for an active call."
    )
    active = serializers.BooleanField(required=False)
    url = serializers.CharField(required=False, help_text="WebSocket URL for a ready join.")
    token = serializers.CharField(required=False, help_text="Short-lived grant for a ready join.")
    regional_url = serializers.CharField(required=False)
    media_addresses = serializers.ListField(child=serializers.IPAddressField(), required=False)


class EndConversationCallSerializer(serializers.Serializer):
    ended = serializers.BooleanField()


class MemberCalls(APIView):
    authentication_classes = [BearerAuthentication]
    permission_classes = [IsMember]

    def _execute(self, request, conversation, device, body):
        assignment = claimed_assignment(
            request.user, conversation, device, request.headers["Authorization"], request.user.pk
        )
        result = Response(
            calls_action(
                request.user, conversation, assignment, body, request.headers.get("Idempotency-Key")
            )
        )
        result["Cache-Control"] = "private, no-store"
        return result

    @extend_schema(responses=ConversationCallListSerializer)
    def get(self, request, conversation, device):
        return self._execute(request, conversation, device, None)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "Idempotency-Key", str, OpenApiParameter.HEADER, description="Required for create."
            ),
        ],
        request=PolymorphicProxySerializer(
            component_name="ConversationCallAction",
            serializers=[CreateConversationCallInput, ExistingConversationCallInput],
            resource_type_field_name=None,
        ),
        responses={
            200: PolymorphicProxySerializer(
                component_name="ConversationCallResult",
                serializers=[ConversationCallActionResultSerializer, EndConversationCallSerializer],
                resource_type_field_name=None,
            )
        },
    )
    def post(self, request, conversation, device):
        return self._execute(request, conversation, device, request.data)


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
@_protected
def staff_calls(request, member_id, conversation):
    supplied = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not supplied.isascii() or not compare_digest(supplied, browser_binding(request.staff_auth)):
        return JsonResponse({"detail": "Sign in again."}, status=401)
    try:
        assignment = claimed_assignment(
            request.user,
            conversation,
            request.headers.get("X-MotherWell-Device-ID", ""),
            "Bearer " + issue_browser_delegation(request.staff_auth, member_id),
            member_id,
        )
        body = None
        if request.method == "POST":
            if request.content_type != "application/json" or len(request.body) > 2048:
                return JsonResponse({"detail": "Invalid call action."}, status=400)
            body = json.loads(request.body)
        return JsonResponse(
            calls_action(
                request.user, conversation, assignment, body, request.headers.get("Idempotency-Key")
            )
        )
    except (ValueError, UnicodeError):
        return JsonResponse({"detail": "Invalid call action."}, status=400)
    except APIException as exc:
        return JsonResponse({"detail": str(exc.detail)}, status=exc.status_code)
