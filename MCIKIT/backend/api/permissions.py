from rest_framework.permissions import BasePermission


class IsProUser(BasePermission):
    message = "ProUser or SuperUser role is required."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_pro_user())


class IsEventOrganizer(BasePermission):
    message = "Only event organizers may perform this action."

    def has_object_permission(self, request, view, obj):
        event = getattr(obj, "event", obj)
        return bool(
            request.user and request.user.is_authenticated and event.is_user_organizer(request.user)
        )


class IsReviewOwnerOrEventOrganizer(BasePermission):
    message = "Only the review author or an event organizer may perform this action."

    def has_object_permission(self, request, view, obj):
        if not (request.user and request.user.is_authenticated):
            return False
        return obj.user_id == request.user.id or obj.event.is_user_organizer(request.user)
