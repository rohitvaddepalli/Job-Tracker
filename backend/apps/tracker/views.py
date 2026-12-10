from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ApplicationStatus, EmailEvent, JobApplication
from .serializers import (
    EmailEventSerializer,
    JobApplicationCreateUpdateSerializer,
    JobApplicationDetailSerializer,
    JobApplicationListSerializer,
)
from .services import _apply_status_transition


class JobApplicationViewSet(viewsets.ModelViewSet):
    def get_queryset(self):
        qs = (
            JobApplication.objects.filter(user=self.request.user)
            .annotate(email_count=Count("events"))
            .prefetch_related(
                Prefetch(
                    "events",
                    queryset=EmailEvent.objects.order_by("-received_at"),
                    to_attr="prefetched_events",
                )
            )
            .order_by("-last_activity_at")
        )

        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)

        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(company_name__icontains=search)
                | Q(role_title__icontains=search)
                | Q(notes__icontains=search)
            )

        action_req = self.request.query_params.get("action_required")
        if action_req is not None:
            if action_req.lower() in ("true", "1", "yes"):
                qs = qs.filter(action_required=True)
            elif action_req.lower() in ("false", "0", "no"):
                qs = qs.filter(action_required=False)

        return qs

    def get_serializer_class(self):
        if self.action == "retrieve":
            return JobApplicationDetailSerializer
        if self.action in ("create", "update", "partial_update"):
            return JobApplicationCreateUpdateSerializer
        return JobApplicationListSerializer

    def perform_create(self, serializer):
        now = timezone.now()
        serializer.save(
            user=self.request.user,
            applied_at=now,
            last_activity_at=now,
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        instance = self.get_queryset().get(pk=serializer.instance.pk)
        return Response(
            JobApplicationDetailSerializer(instance).data,
            status=status.HTTP_201_CREATED,
        )

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        # Lock status automatically if user manually changes status without explicitly unlocking
        save_kwargs = {"last_activity_at": timezone.now()}
        if "status" in serializer.validated_data and "is_status_locked" not in request.data:
            save_kwargs["is_status_locked"] = True

        serializer.save(**save_kwargs)
        refreshed = self.get_queryset().get(pk=instance.pk)
        return Response(JobApplicationDetailSerializer(refreshed).data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        base_qs = JobApplication.objects.filter(user=request.user)
        total = base_qs.count()
        counts = {
            s: 0
            for s in (
                ApplicationStatus.APPLIED,
                ApplicationStatus.ASSESSMENT,
                ApplicationStatus.INTERVIEW,
                ApplicationStatus.OFFER,
                ApplicationStatus.REJECTED,
            )
        }
        for row in base_qs.values("status").annotate(cnt=Count("id")):
            if row["status"] in counts:
                counts[row["status"]] = row["cnt"]

        active_pipelines = (
            counts[ApplicationStatus.ASSESSMENT] + counts[ApplicationStatus.INTERVIEW]
        )
        non_applied = total - counts[ApplicationStatus.APPLIED]
        response_rate_pct = round((non_applied / total) * 100, 1) if total > 0 else 0.0
        action_required_count = base_qs.filter(action_required=True).count()

        return Response(
            {
                "total_applications": total,
                "active_pipelines": active_pipelines,
                "response_rate_pct": response_rate_pct,
                "action_required_count": action_required_count,
                "by_status": counts,
            }
        )


class EmailEventListView(APIView):
    def get(self, request):
        qs = EmailEvent.objects.filter(user=request.user).order_by("-received_at")
        needs_review = request.query_params.get("needs_review")
        if needs_review is not None and needs_review.lower() in ("true", "1", "yes"):
            qs = qs.filter(needs_review=True)
        return Response({"results": EmailEventSerializer(qs[:50], many=True).data})


class EmailEventReassignView(APIView):
    def post(self, request, pk):
        event = get_object_or_404(EmailEvent, pk=pk, user=request.user)
        app_id = request.data.get("application_id")
        if not app_id:
            return Response(
                {"detail": "application_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        application = get_object_or_404(JobApplication, pk=app_id, user=request.user)
        event.application = application
        event.needs_review = False
        event.save(update_fields=["application", "needs_review"])

        _apply_status_transition(
            application=application,
            event_type=event.event_type,
            received_at=event.received_at,
            action_required=event.action_required,
            deadline=event.extracted_deadline,
        )
        return Response(EmailEventSerializer(event).data)
