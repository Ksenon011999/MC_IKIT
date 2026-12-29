from django.urls import path

from .api_views import (
    ApplicationApproveView,
    ApplicationCancelView,
    ApplicationDetailView,
    ApplicationListCreateView,
    ApplicationRejectView,
    ApplicationReportExportView,
    ApplicationReportView,
    NotificationListView,
    NotificationReadAllView,
    NotificationReadView,
    WebhookDetailView,
    WebhookListCreateView,
)

app_name = "workflow_api"

urlpatterns = [
    path("applications/", ApplicationListCreateView.as_view(), name="application-list"),
    path("applications/<int:pk>/", ApplicationDetailView.as_view(), name="application-detail"),
    path(
        "applications/<int:pk>/approve/",
        ApplicationApproveView.as_view(),
        name="application-approve",
    ),
    path(
        "applications/<int:pk>/reject/",
        ApplicationRejectView.as_view(),
        name="application-reject",
    ),
    path(
        "applications/<int:pk>/cancel/",
        ApplicationCancelView.as_view(),
        name="application-cancel",
    ),
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path(
        "notifications/read-all/",
        NotificationReadAllView.as_view(),
        name="notification-read-all",
    ),
    path(
        "notifications/<int:pk>/read/",
        NotificationReadView.as_view(),
        name="notification-read",
    ),
    path(
        "reports/applications/",
        ApplicationReportView.as_view(),
        name="report-applications",
    ),
    path(
        "reports/applications/export/",
        ApplicationReportExportView.as_view(),
        name="report-applications-export",
    ),
    path("webhooks/", WebhookListCreateView.as_view(), name="webhook-list"),
    path("webhooks/<int:pk>/", WebhookDetailView.as_view(), name="webhook-detail"),
]
