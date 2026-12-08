from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import Notification


User = get_user_model()


def create_notification(
    recipient,
    title,
    message,
    notification_type,
    data=None
):
    if recipient is None:
        return None

    return Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        notification_type=notification_type,
        data=data or {}
    )


def notify_admins(
    title,
    message,
    notification_type,
    data=None
):
    admins = User.objects.filter(
        is_active=True
    ).filter(
        Q(is_staff=True) |
        Q(is_superuser=True)
    )

    notifications = [
        Notification(
            recipient=admin,
            title=title,
            message=message,
            notification_type=notification_type,
            data=data or {}
        )
        for admin in admins
    ]

    return Notification.objects.bulk_create(
        notifications
    )



def notify_business_verification(
    business,
    old_status,
    old_note
):

    new_status = business.verification_status

    if (
        old_status == new_status
        and old_note == business.verification_note
    ):
        return None

    messages = {
        "under_review": (
            "Business Profile Under Review",
            "Your business profile is under review."
        ),

        "verified": (
            "Business Profile Verified",
            "Your business profile has been successfully verified."
        ),

        "requires_change": (
            "Business Profile Changes Required",
            "Please review the admin feedback "
            "and update your business profile."
        ),

        "rejected": (
            "Business Verification Rejected",
            "Your business verification has been rejected. "
            "Please check the review details."
        ),
    }

    if new_status not in messages:
        return None

    title, message = messages[new_status]

    return create_notification(
        recipient=business.user,
        title=title,
        message=message,
        notification_type=f"business_verification_{new_status}",
        data={
            "business_id": business.id,
            "status": new_status
        }
    )