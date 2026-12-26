from django.urls import path
from . import views

app_name = "students"
urlpatterns = [
    path("apply/", views.apply, name="apply"),
    path("applicant/", views.applicant_dashboard, name="applicant_dashboard"),
    path("applicant/document/<int:pk>/delete/", views.delete_document, name="delete_document"),
    path("applicant/summary.pdf", views.application_summary, name="application_summary"),
    path("letter-ready/", views.letter_ready, name="letter_ready"),
    path("letter.pdf", views.acceptance_letter, name="acceptance_letter"),
    path("attendance/", views.mark_attendance, name="attendance"),
    path("status/", views.check_status, name="check_status"),
    path("status/letter.pdf", views.applicant_letter, name="applicant_letter"),
    path("my-letter.pdf", views.my_letter, name="my_letter"),
]
