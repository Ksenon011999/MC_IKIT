from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie


@login_required
@ensure_csrf_cookie
def index(request, path=""):
    """Отдать оболочку SPA-интерфейса модуля 7 для /workflow/ и вложенных путей."""

    if not getattr(settings, "MODULE7_UI_ENABLED", True):
        raise Http404("Workflow UI is disabled.")

    user = request.user
    context = {
        "page_title": "Автоматизация мероприятий",
        "current_user": {
            "id": user.pk,
            "username": user.username,
            "name": user.Name_User,
            "group": user.Number_of_group,
            "role": user.role,
            "is_pro": user.is_pro_user(),
            "is_super": user.is_super_user(),
        },
    }
    return render(request, "workflow/index.html", context)
