from notifications.services import create_notification


def notify_meeting_participants(
    meeting,
    event,
    recipients=None
):

    messages = {

        "scheduled": (
            "New Meeting Scheduled",
            f"You have been invited to a meeting: "
            f"'{meeting.title}'. Please check the meeting details."
        ),

        "updated": (
            "Meeting Updated",
            f"The meeting '{meeting.title}' has been updated."
        ),

        "cancelled": (
            "Meeting Cancelled",
            f"The meeting '{meeting.title}' has been cancelled."
        ),

        "removed": (
            "Meeting Invitation Removed",
            f"You are no longer a participant in "
            f"the meeting '{meeting.title}'."
        ),
    }

    title, message = messages[event]

    if recipients is None:
        recipients = meeting.participants.all()

    notification_data = {
        "meeting_id": meeting.id,
        "business_id": meeting.business_id,
        "project_id": meeting.project_id,
        "meeting_date": str(meeting.meeting_date),
        "start_time": str(meeting.start_time),
        "end_time": str(meeting.end_time),
        "timezone": meeting.timezone,
        "status": meeting.status,
    }

    for participant in recipients:

        if not participant.is_active:
            continue

        create_notification(
            recipient=participant,
            title=title,
            message=message,
            notification_type=f"meeting_{event}",
            data=notification_data
        )