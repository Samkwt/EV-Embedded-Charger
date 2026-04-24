"""URL configuration for the results app."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard_home, name="dashboard"),
    path("runs/<uuid:run_id>/", views.run_detail, name="run_detail"),
    path("tests/", views.test_history, name="test_history"),
    path("bugs/", views.bug_list, name="bug_list"),
    path("bugs/new/", views.bug_create, name="bug_create"),
]
