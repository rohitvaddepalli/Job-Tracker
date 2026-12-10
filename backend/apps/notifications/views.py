from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification, PushSubscription
from .serializers import NotificationSerializer


class NotificationListView(APIView):
    def get(self, request):
        qs = Notification.objects.filter(user=request.user).select_related("application").order_by(
            "-created_at"
        )
        unread_count = qs.filter(is_read=False).count()
        items = NotificationSerializer(qs[:50], many=True).data
        return Response(
            {
                "unread_count": unread_count,
                "results": items,
                "vapid_public_key": settings.VAPID_PUBLIC_KEY or None,
            }
        )


class NotificationMarkReadView(APIView):
    def post(self, request, pk):
        notif = get_object_or_404(Notification, pk=pk, user=request.user)
        if not notif.is_read:
            notif.is_read = True
            notif.save(update_fields=["is_read"])
        return Response({"id": str(notif.id), "is_read": True})


class NotificationMarkAllReadView(APIView):
    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True
        )
        return Response({"marked_read": updated})


class PushSubscribeView(APIView):
    def post(self, request):
        endpoint = request.data.get("endpoint")
        keys = request.data.get("keys") or {}
        p256dh = keys.get("p256dh")
        auth = keys.get("auth")

        if not endpoint or not p256dh or not auth:
            return Response(
                {"detail": "endpoint, keys.p256dh, and keys.auth are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sub, _ = PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={"user": request.user, "p256dh": p256dh, "auth": auth},
        )
        return Response({"id": str(sub.id)}, status=status.HTTP_201_CREATED)
