from django.db import models
from django.conf import settings


class Notification(models.Model):

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications"
    )

    title = models.CharField(max_length=255)

    message = models.TextField()

    notification_type = models.CharField(
        max_length=50
    )

    data = models.JSONField(
        default=dict,
        blank=True
    )

    is_read = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at", "-id"]

        indexes = [
            models.Index(
                fields=[
                    "recipient",
                    "is_read",
                    "-created_at"
                ]
            )
        ]

    def __str__(self):
        return f"{self.recipient_id} - {self.title}"