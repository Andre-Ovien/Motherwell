from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from core.idempotency import idempotent

from . import services
from .models import Notification, NotificationPreference, PushDevice
from .serializers import (
    DeviceSerializer,
    EmptySerializer,
    NotificationSerializer,
    PreferenceInputSerializer,
    PreferenceSerializer,
    RegisterDeviceSerializer,
    UnreadCountSerializer,
    VersionSerializer,
)

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key", str, OpenApiParameter.HEADER, required=True
)


class IsVerifiedNotificationUser(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.email_verified_at)


def visible_inbox(user):
    from .routing import visible_notifications

    return visible_notifications(user, Notification.objects.filter(recipient=user))


class DevicesView(generics.ListAPIView):
    permission_classes = [IsVerifiedNotificationUser]
    serializer_class = DeviceSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PushDevice.objects.none()
        return PushDevice.objects.filter(user=self.request.user)

    def validate_idempotency_replay(self, request, data):
        row = get_object_or_404(PushDevice, pk=data["id"], user=request.user)
        if (
            row.version != data["version"]
            or not row.is_active
            or row.auth_session_id != getattr(request.auth, "pk", None)
        ):
            raise services.Conflict("The installation changed. Use a new action key.")

    @extend_schema(
        request=RegisterDeviceSerializer,
        responses={200: DeviceSerializer, 201: DeviceSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("notifications.device.register")
    def post(self, request):
        data = RegisterDeviceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row, created = services.register_device(
            actor=request.user, auth_session=request.auth, **data.validated_data
        )
        return Response(DeviceSerializer(row).data, status=201 if created else 200)


class UnregisterDeviceView(APIView):
    permission_classes = [IsVerifiedNotificationUser]

    def check_idempotency_access(self, request, device_id):
        get_object_or_404(PushDevice, pk=device_id, user=request.user)

    def validate_idempotency_replay(self, request, data):
        row = get_object_or_404(PushDevice, pk=data["id"], user=request.user)
        if row.version != data["version"] or row.is_active:
            raise services.Conflict("The installation changed. Use a new action key.")

    @extend_schema(
        operation_id="notifications_device_unregister",
        request=VersionSerializer,
        responses=DeviceSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("notifications.device.unregister")
    def post(self, request, device_id):
        data = VersionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = services.unregister_device(
            actor=request.user, device_id=device_id, **data.validated_data
        )
        return Response(DeviceSerializer(row).data)


class PreferencesView(APIView):
    permission_classes = [IsVerifiedNotificationUser]

    def validate_idempotency_replay(self, request, data):
        current = NotificationPreference.objects.filter(user=request.user).first()
        if current is None or current.version != data["version"]:
            raise services.Conflict("The preferences changed. Use a new action key.")

    @extend_schema(responses=PreferenceSerializer)
    def get(self, request):
        pref = NotificationPreference.objects.filter(user=request.user).first()
        if pref is None:
            pref = NotificationPreference(version=0)
        return Response(PreferenceSerializer(pref).data)

    @extend_schema(
        request=PreferenceInputSerializer,
        responses=PreferenceSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("notifications.preferences.update")
    def patch(self, request):
        data = PreferenceInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = services.update_preferences(actor=request.user, **data.validated_data)
        return Response(PreferenceSerializer(row).data)


class InboxView(generics.ListAPIView):
    permission_classes = [IsVerifiedNotificationUser]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return visible_inbox(self.request.user)


class InboxDetailView(generics.RetrieveAPIView):
    permission_classes = [IsVerifiedNotificationUser]
    serializer_class = NotificationSerializer
    lookup_url_kwarg = "notification_id"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return visible_inbox(self.request.user)


class ReadNotificationView(APIView):
    permission_classes = [IsVerifiedNotificationUser]

    def check_idempotency_access(self, request, notification_id):
        get_object_or_404(visible_inbox(request.user), pk=notification_id)

    @extend_schema(
        request=EmptySerializer, responses=NotificationSerializer, parameters=[IDEMPOTENCY_HEADER]
    )
    @idempotent("notifications.inbox.read")
    def post(self, request, notification_id):
        data = EmptySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = get_object_or_404(visible_inbox(request.user).select_for_update(), pk=notification_id)
        if row.read_at is None:
            row.read_at = timezone.now()
            row.save(update_fields=["read_at", "updated_at"])
        return Response(NotificationSerializer(row).data)


class UnreadCountView(APIView):
    permission_classes = [IsVerifiedNotificationUser]

    @extend_schema(responses=UnreadCountSerializer)
    def get(self, request):
        return Response(
            {"unread_count": visible_inbox(request.user).filter(read_at__isnull=True).count()}
        )
