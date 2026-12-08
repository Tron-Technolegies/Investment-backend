from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "recipient",
        "title",
        "notification_type",
        "is_read",
        "created_at",
    ]

    list_filter = [
        "notification_type",
        "is_read",
    ]

    search_fields = [
        "recipient__email",
        "title",
        "message",
    ]