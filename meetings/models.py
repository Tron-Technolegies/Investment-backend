from django.db import models
from django.conf import settings


class Meeting(models.Model):

    PLATFORM_CHOICES = [
        ("google_meet", "Google Meet"),
        ("microsoft_teams", "Microsoft Teams"),
        ("zoom", "Zoom"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("cancelled", "Cancelled"),
    ]

    title = models.CharField(max_length=255)

    business = models.ForeignKey(
        "businesses.BusinessProfile",
        on_delete=models.PROTECT,
        related_name="meetings"
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="meetings",
        null=True,
        blank=True
    )

    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="scheduled_meetings"
    )

    meeting_date = models.DateField()

    timezone = models.CharField(
        max_length=100,
        default="Asia/Kolkata"
    )

    start_time = models.TimeField()

    end_time = models.TimeField()

    starts_at = models.DateTimeField()

    ends_at = models.DateTimeField()

    meeting_link = models.URLField(max_length=2000)

    platform = models.CharField(
        max_length=30,
        choices=PLATFORM_CHOICES
    )

    agenda = models.TextField(blank=True, default="")

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="scheduled"
    )

    cancellation_reason = models.TextField(
        blank=True,
        default=""
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_meetings"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["starts_at", "id"]

    def __str__(self):
        return self.title