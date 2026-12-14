from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from urllib.parse import urlparse

from django.utils import timezone
from rest_framework import serializers
from django.contrib.auth import get_user_model

from .models import Meeting


User = get_user_model()


class MeetingSerializer(serializers.ModelSerializer):

    business_name = serializers.CharField(
        source="business.business_trade_name",
        read_only=True
    )

    project_name = serializers.CharField(
        source="project.project_name",
        read_only=True,
        default=None
    )

    platform_label = serializers.CharField(
        source="get_platform_display",
        read_only=True
    )

    participants = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.filter(is_active=True)
    )

    participant_details = serializers.SerializerMethodField()

    duration_minutes = serializers.SerializerMethodField()

    meeting_state = serializers.SerializerMethodField()

    class Meta:
        model = Meeting

        fields = [
            "id",
            "title",
            "business",
            "business_name",
            "project",
            "project_name",
            "participants",
            "participant_details",
            "meeting_date",
            "timezone",
            "start_time",
            "end_time",
            "starts_at",
            "ends_at",
            "duration_minutes",
            "meeting_link",
            "platform",
            "platform_label",
            "agenda",
            "status",
            "meeting_state",
            "cancellation_reason",
            "cancelled_at",
            "created_by",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "starts_at",
            "ends_at",
            "status",
            "cancellation_reason",
            "cancelled_at",
            "created_by",
            "created_at",
            "updated_at",
        ]

    def get_participant_details(self, obj):

        return [
            {
                "id": user.id,
                "name": user.get_full_name() or user.username,
                "email": user.email,
                "user_type": user.user_type,
            }
            for user in obj.participants.all()
        ]

    def get_duration_minutes(self, obj):

        return int(
            (obj.ends_at - obj.starts_at).total_seconds() / 60
        )

    def get_meeting_state(self, obj):

        if obj.status == "cancelled":
            return "cancelled"

        now = timezone.now()

        if obj.ends_at <= now:
            return "past"

        if obj.starts_at <= now:
            return "ongoing"

        return "upcoming"

    def validate_meeting_link(self, value):

        parsed = urlparse(value)

        if parsed.scheme != "https" or not parsed.hostname:
            raise serializers.ValidationError(
                "Provide a valid HTTPS meeting link."
            )

        return value

    def validate_participants(self, value):

        if not value:
            raise serializers.ValidationError(
                "Select at least one participant."
            )

        return value

    def validate(self, attrs):

        instance = self.instance

        def get_value(field, default=None):

            if field in attrs:
                return attrs[field]

            if instance:
                return getattr(instance, field)

            return default

        business = get_value("business")
        project = get_value("project")

        if project and project.business_id != business.id:
            raise serializers.ValidationError({
                "project": "This project does not belong to the selected business."
            })

        meeting_date = get_value("meeting_date")
        start_time = get_value("start_time")
        end_time = get_value("end_time")
        timezone_name = get_value(
            "timezone",
            "Asia/Kolkata"
        )

        try:
            tz = ZoneInfo(timezone_name)

        except (ZoneInfoNotFoundError, ValueError):
            raise serializers.ValidationError({
                "timezone": "Invalid timezone."
            })

        starts_at = datetime.combine(
            meeting_date,
            start_time
        ).replace(tzinfo=tz).astimezone(
            dt_timezone.utc
        )

        ends_at = datetime.combine(
            meeting_date,
            end_time
        ).replace(tzinfo=tz).astimezone(
            dt_timezone.utc
        )

        if ends_at <= starts_at:
            raise serializers.ValidationError({
                "end_time": "End time must be after start time."
            })

        schedule_fields = {
            "meeting_date",
            "start_time",
            "end_time",
            "timezone",
        }

        if not instance or schedule_fields.intersection(attrs):

            if starts_at <= timezone.now():
                raise serializers.ValidationError({
                    "start_time": "Meeting must be scheduled in the future."
                })

        attrs["starts_at"] = starts_at
        attrs["ends_at"] = ends_at

        return attrs