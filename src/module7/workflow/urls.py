from django.urls import re_path

from . import views

app_name = "workflow"

urlpatterns = [
    re_path(r"^(?P<path>.*)$", views.index, name="index"),
]
