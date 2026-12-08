from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

from .models import Notification
from .serializers import NotificationSerializer


class NotificationPagination(PageNumberPagination):

    page_size = 20

    page_size_query_param = "page_size"

    max_page_size = 100


class NotificationListView(generics.ListAPIView):

    permission_classes = [IsAuthenticated]

    serializer_class = NotificationSerializer

    pagination_class = NotificationPagination

    def get_queryset(self):

        queryset = Notification.objects.filter(
            recipient=self.request.user
        )

        unread = self.request.query_params.get(
            "unread"
        )

        if unread == "true":
            queryset = queryset.filter(
                is_read=False
            )

        return queryset


class NotificationUnreadCountView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        count = Notification.objects.filter(
            recipient=request.user,
            is_read=False
        ).count()

        return Response({
            "unread_count": count
        })


class NotificationMarkReadView(APIView):

    permission_classes = [IsAuthenticated]

    def patch(self, request, notification_id):

        notification = get_object_or_404(
            Notification,
            id=notification_id,
            recipient=request.user
        )

        if not notification.is_read:

            notification.is_read = True

            notification.save(
                update_fields=["is_read"]
            )

        return Response({
            "message": "Notification marked as read.",
            "id": notification.id,
            "is_read": True
        })


class NotificationMarkAllReadView(APIView):

    permission_classes = [IsAuthenticated]

    def patch(self, request):

        updated_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False
        ).update(
            is_read=True
        )

        return Response({
            "message": "All notifications marked as read.",
            "updated_count": updated_count
        })