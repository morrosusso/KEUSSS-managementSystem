from django.urls import path
from . import views, views_public

app_name = "core"
urlpatterns = [
    path("", views_public.landing, name="home"),
    path("portal/", views_public.portal, name="portal"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("reports/", views.reports, name="reports"),
    path("notices/", views.notice_board, name="notices"),
    path("messages/", views.inbox, name="inbox"),
]
