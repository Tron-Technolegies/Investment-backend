from django.contrib import admin
from .models import Meeting


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "title",
        "business",
        "meeting_date",
        "start_time",
        "end_time",
        "platform",
        "status",
    ]

    list_filter = [
        "platform",
        "status",
        "meeting_date"
    ]

    search_fields = [
        "title",
        "business__business_trade_name",
        "project__project_name",
    ]

    filter_horizontal = ["participants"]