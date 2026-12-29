"""
URL configuration for MCIKIT project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from backend.api.docs import openapi_schema

urlpatterns = [
    path("admin/", admin.site.urls),
    path("main/", include("backend.main.urls")),
    path("users/", include("backend.users.urls", namespace="users")),
    path("", include("backend.start_page.urls")),
    path("accounts", include("django.contrib.auth.urls")),
    path("add_event/", include("backend.add_event.urls", namespace="add_events")),
    path("workflow/", include("module7.workflow.urls", namespace="workflow")),
    path("api/v1/", include("backend.api.urls", namespace="api")),
    path("api/v1/", include("module7.workflow.api_urls")),
    path("api/schema/", openapi_schema, name="api-schema"),
    path(
        "api/docs/",
        TemplateView.as_view(template_name="api/swagger_ui.html"),
        name="api-docs",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
