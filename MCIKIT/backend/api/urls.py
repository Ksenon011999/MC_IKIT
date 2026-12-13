from django.urls import path

from .views import (
    EventDetailView,
    EventListCreateView,
    EventRegistrationDetailView,
    EventRegistrationListCreateView,
    EventReviewListCreateView,
    ReviewDetailView,
    UserDetailView,
    UserListView,
)

app_name = "api"

urlpatterns = [
    path("events/", EventListCreateView.as_view(), name="event-list"),
    path("events/<int:pk>/", EventDetailView.as_view(), name="event-detail"),
    path(
        "events/<int:event_id>/reviews/",
        EventReviewListCreateView.as_view(),
        name="event-reviews",
    ),
    path(
        "events/<int:event_id>/registrations/",
        EventRegistrationListCreateView.as_view(),
        name="event-registrations",
    ),
    path(
        "events/<int:event_id>/registrations/<int:user_id>/",
        EventRegistrationDetailView.as_view(),
        name="event-registration-detail",
    ),
    path("reviews/<int:pk>/", ReviewDetailView.as_view(), name="review-detail"),
    path("users/", UserListView.as_view(), name="user-list"),
    path("users/<int:pk>/", UserDetailView.as_view(), name="user-detail"),
]
