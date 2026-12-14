from django.urls import path
from . import views


urlpatterns = [
    path("",views.MeetingListCreateView.as_view(),name="meeting-list-create"),
    path("participants/",views.MeetingParticipantsView.as_view(),name="meeting-participants"),
    path("<int:meeting_id>/",views.MeetingDetailView.as_view(),name="meeting-detail"),
    path("<int:meeting_id>/cancel/",views.MeetingCancelView.as_view(),name="meeting-cancel"),
]