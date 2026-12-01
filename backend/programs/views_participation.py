from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from core.audit import record_event

from .participation import assigned_participation_member, participation_records
from .policy import require_member
from .serializers import ParticipationSerializer


class ParticipationView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ParticipationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return participation_records(None)
        member = require_member(self.request.user)
        return participation_records(member.pk)

    @extend_schema(
        description="Own video attempts and provider-confirmed connection/admission evidence. Reservations do not establish attendance; no duration or clinical participation is inferred."
    )
    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "program.participation_read", request.user)
        return response


class StaffParticipationView(ParticipationView):
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return participation_records(None)
        self.member = assigned_participation_member(self.request.user, self.kwargs["member_id"])
        return participation_records(self.member.pk)

    @extend_schema(
        description="Currently assigned staff may review a member's video connection/admission evidence. Administrator status alone grants no access."
    )
    def list(self, request, *args, **kwargs):
        response = generics.ListAPIView.list(self, request, *args, **kwargs)
        record_event(request.user, "program.participation_staff_read", self.member)
        return response
