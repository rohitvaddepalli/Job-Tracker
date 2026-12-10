import csv
import io
import json

from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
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
from .services import _apply_status_transition, normalize_company_name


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

    @action(detail=False, methods=["get"], url_path="export")
    def export_data(self, request):
        export_fmt = (request.query_params.get("export_format") or "json").lower()
        apps = JobApplication.objects.filter(user=request.user).order_by("-last_activity_at")
        rows = [
            {
                "company_name": app.company_name,
                "role_title": app.role_title,
                "status": app.status,
                "source_platform": app.source_platform or "",
                "job_url": app.job_url or "",
                "salary_range": app.salary_range or "",
                "location": app.location or "",
                "notes": app.notes,
                "action_required": app.action_required,
                "applied_at": app.applied_at.isoformat(),
                "last_activity_at": app.last_activity_at.isoformat(),
            }
            for app in apps
        ]

        if export_fmt == "csv":
            buf = io.StringIO()
            fieldnames = [
                "company_name",
                "role_title",
                "status",
                "source_platform",
                "job_url",
                "salary_range",
                "location",
                "notes",
                "action_required",
                "applied_at",
                "last_activity_at",
            ]
            writer = csv.DictWriter(buf, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
            resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = 'attachment; filename="job-tracker-applications.csv"'
            return resp

        resp = HttpResponse(
            json.dumps(rows, indent=2),
            content_type="application/json; charset=utf-8",
        )
        resp["Content-Disposition"] = 'attachment; filename="job-tracker-applications.json"'
        return resp

    @action(detail=False, methods=["post"], url_path="import")
    def import_data(self, request):
        raw_items: list[dict] = []
        uploaded = request.FILES.get("file")

        if uploaded is not None:
            content = uploaded.read().decode("utf-8-sig", errors="replace")
            filename = (uploaded.name or "").lower()
            if filename.endswith(".json") or content.lstrip().startswith(("[", "{")):
                try:
                    parsed = json.loads(content)
                except json.JSONDecodeError:
                    return Response(
                        {"detail": "Invalid JSON file."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if isinstance(parsed, dict) and isinstance(parsed.get("applications"), list):
                    raw_items = parsed["applications"]
                elif isinstance(parsed, list):
                    raw_items = parsed
                else:
                    return Response(
                        {"detail": "JSON must be an array of applications."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            else:
                reader = csv.DictReader(io.StringIO(content))
                raw_items = list(reader)
        elif isinstance(request.data, list):
            raw_items = request.data
        elif isinstance(request.data, dict) and isinstance(request.data.get("applications"), list):
            raw_items = request.data["applications"]
        else:
            return Response(
                {"detail": "Provide a CSV/JSON file or an applications array."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        valid_statuses = {choice.value for choice in ApplicationStatus}
        now = timezone.now()
        imported = 0
        skipped = 0

        for item in raw_items:
            if not isinstance(item, dict):
                skipped += 1
                continue

            norm = {str(k).strip().lower().replace(" ", "_"): v for k, v in item.items() if k}
            company = str(
                norm.get("company_name") or norm.get("company") or ""
            ).strip()[:200]
            role = str(
                norm.get("role_title")
                or norm.get("role")
                or norm.get("title")
                or norm.get("job_title")
                or norm.get("position")
                or ""
            ).strip()[:200]

            if not company or not role:
                skipped += 1
                continue

            raw_status = str(norm.get("status") or norm.get("stage") or "applied").strip().lower()
            app_status = raw_status if raw_status in valid_statuses else ApplicationStatus.APPLIED

            raw_applied = norm.get("applied_at") or norm.get("date_applied") or ""
            applied_dt = now
            if raw_applied:
                parsed_dt = parse_datetime(str(raw_applied))
                if parsed_dt is not None:
                    applied_dt = (
                        timezone.make_aware(parsed_dt)
                        if timezone.is_naive(parsed_dt)
                        else parsed_dt
                    )
                else:
                    parsed_d = parse_date(str(raw_applied))
                    if parsed_d is not None:
                        applied_dt = timezone.make_aware(
                            timezone.datetime.combine(parsed_d, timezone.datetime.min.time())
                        )

            JobApplication.objects.create(
                user=request.user,
                company_name=company,
                normalized_company=normalize_company_name(company),
                role_title=role,
                status=app_status,
                source_platform=str(
                    norm.get("source_platform") or norm.get("source") or norm.get("platform") or ""
                ).strip()[:100]
                or None,
                job_url=(
                    str(norm.get("job_url") or norm.get("url") or norm.get("link") or "").strip()[
                        :500
                    ]
                    or None
                ),
                salary_range=str(
                    norm.get("salary_range") or norm.get("salary") or norm.get("compensation") or ""
                ).strip()[:100]
                or None,
                location=str(norm.get("location") or "").strip()[:200] or None,
                notes=str(norm.get("notes") or "").strip(),
                action_required=str(norm.get("action_required") or "").strip().lower()
                in ("true", "1", "yes"),
                applied_at=applied_dt,
                last_activity_at=applied_dt,
            )
            imported += 1

        return Response(
            {"imported": imported, "skipped": skipped},
            status=status.HTTP_201_CREATED,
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
