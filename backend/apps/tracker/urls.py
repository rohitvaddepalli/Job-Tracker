from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import EmailEventListView, EmailEventReassignView, JobApplicationViewSet

router = DefaultRouter()
router.register("applications", JobApplicationViewSet, basename="applications")

urlpatterns = [
    path("", include(router.urls)),
    path("events/", EmailEventListView.as_view(), name="events-list"),
    path("events/<uuid:pk>/reassign/", EmailEventReassignView.as_view(), name="events-reassign"),
]
