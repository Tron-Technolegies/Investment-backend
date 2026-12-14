from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.contrib.auth import get_user_model

from rest_framework.views import APIView
from rest_framework.permissions import (
    IsAuthenticated,
    IsAdminUser
)
from rest_framework.response import Response
from rest_framework import status

from .models import Meeting
from .serializers import MeetingSerializer
from .services import notify_meeting_participants


User = get_user_model()


def is_admin(user):

    return user.is_staff or user.is_superuser


def accessible_meetings(user):

    queryset = Meeting.objects.select_related(
        "business",
        "project",
        "created_by"
    ).prefetch_related("participants")

    if is_admin(user):
        return queryset

    return queryset.filter(participants=user).distinct()


class MeetingListCreateView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        meetings = accessible_meetings(request.user)

        selected_status = request.query_params.get("status")
        search = request.query_params.get("search", "").strip()

        now = timezone.now()

        if selected_status == "upcoming":

            meetings = meetings.filter(
                status="scheduled",
                ends_at__gt=now
            )

        elif selected_status == "past":

            meetings = meetings.filter(
                status="scheduled",
                ends_at__lte=now
            ).order_by("-starts_at")

        elif selected_status == "cancelled":

            meetings = meetings.filter(
                status="cancelled"
            )

        elif selected_status not in (None, "", "all"):

            return Response(
                {"detail": "Invalid meeting status filter."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if search:

            meetings = meetings.filter(
                Q(title__icontains=search) |
                Q(
                    business__business_trade_name__icontains=search
                ) |
                Q(project__project_name__icontains=search)
            )

        serializer = MeetingSerializer(
            meetings,
            many=True,
            context={"request": request}
        )

        return Response(serializer.data)

    @transaction.atomic
    def post(self, request):

        if not is_admin(request.user):

            return Response(
                {"detail": "Only admins can schedule meetings."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = MeetingSerializer(
            data=request.data,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)

        meeting = serializer.save(
            created_by=request.user
        )

        # Automatically notify all selected participants.
        notify_meeting_participants(
            meeting=meeting,
            event="scheduled"
        )

        return Response(
            {
                "message": "Meeting scheduled successfully.",
                "meeting": MeetingSerializer(meeting).data
            },
            status=status.HTTP_201_CREATED
        )


class MeetingDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, meeting_id):

        meeting = get_object_or_404(
            accessible_meetings(request.user),
            pk=meeting_id
        )

        return Response(
            MeetingSerializer(meeting).data
        )

    @transaction.atomic
    def patch(self, request, meeting_id):

        if not is_admin(request.user):

            return Response(
                {"detail": "Only admins can update meetings."},
                status=status.HTTP_403_FORBIDDEN
            )

        meeting = get_object_or_404(
            Meeting.objects.select_for_update(),
            pk=meeting_id
        )

        if (
            meeting.status == "cancelled"
            or meeting.ends_at <= timezone.now()
        ):

            return Response(
                {"detail": "This meeting cannot be edited."},
                status=status.HTTP_409_CONFLICT
            )

        old_participant_ids = set(
            meeting.participants.values_list(
                "id",
                flat=True
            )
        )

        previous_data = MeetingSerializer(meeting).data

        serializer = MeetingSerializer(
            meeting,
            data=request.data,
            partial=True
        )

        serializer.is_valid(raise_exception=True)

        meeting = serializer.save()

        new_participant_ids = set(
            meeting.participants.values_list(
                "id",
                flat=True
            )
        )

        current_data = MeetingSerializer(meeting).data

        changed_fields = [
            "title",
            "business",
            "project",
            "meeting_date",
            "timezone",
            "start_time",
            "end_time",
            "meeting_link",
            "platform",
            "agenda",
        ]

        details_changed = any(
            previous_data[field] != current_data[field]
            for field in changed_fields
        )

        added_ids = (
            new_participant_ids - old_participant_ids
        )

        removed_ids = (
            old_participant_ids - new_participant_ids
        )

        retained_ids = (
            old_participant_ids & new_participant_ids
        )

        if details_changed:

            notify_meeting_participants(
                meeting,
                "updated",
                User.objects.filter(id__in=retained_ids)
            )

        if added_ids:

            notify_meeting_participants(
                meeting,
                "scheduled",
                User.objects.filter(id__in=added_ids)
            )

        if removed_ids:

            notify_meeting_participants(
                meeting,
                "removed",
                User.objects.filter(id__in=removed_ids)
            )

        return Response({
            "message": "Meeting updated successfully.",
            "meeting": current_data
        })


class MeetingCancelView(APIView):

    permission_classes = [IsAdminUser]

    @transaction.atomic
    def patch(self, request, meeting_id):

        meeting = get_object_or_404(
            Meeting.objects.select_for_update(),
            pk=meeting_id
        )

        if meeting.status == "cancelled":

            return Response(
                {"detail": "Meeting is already cancelled."},
                status=status.HTTP_409_CONFLICT
            )

        if meeting.ends_at <= timezone.now():

            return Response(
                {"detail": "Past meetings cannot be cancelled."},
                status=status.HTTP_409_CONFLICT
            )

        reason = request.data.get(
            "cancellation_reason",
            ""
        )

        if not isinstance(reason, str):

            return Response(
                {"cancellation_reason": "Enter a valid reason."},
                status=status.HTTP_400_BAD_REQUEST
            )

        meeting.status = "cancelled"
        meeting.cancellation_reason = reason.strip()
        meeting.cancelled_at = timezone.now()

        meeting.save(
            update_fields=[
                "status",
                "cancellation_reason",
                "cancelled_at",
                "updated_at"
            ]
        )

        notify_meeting_participants(
            meeting=meeting,
            event="cancelled"
        )

        return Response({
            "message": "Meeting cancelled successfully.",
            "meeting": MeetingSerializer(meeting).data
        })


class MeetingParticipantsView(APIView):

    permission_classes = [IsAdminUser]

    def get(self, request):

        users = User.objects.filter(
            is_active=True,
            user_type__in=[
                "business",
                "investor",
                "consulting_partner",
                "internal"
            ]
        ).order_by("email")

        search = request.query_params.get("search", "").strip()

        user_type = request.query_params.get("user_type")

        if user_type:
            users = users.filter(user_type=user_type)

        if search:

            users = users.filter(
                Q(email__icontains=search) |
                Q(username__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search)
            )

        return Response([
            {
                "id": user.id,
                "name": user.get_full_name() or user.username,
                "email": user.email,
                "user_type": user.user_type
            }
            for user in users
        ])