from django.urls import path
from . import views

app_name = "assessment"
urlpatterns = [
    path("upload/", views.upload_results, name="upload"),
    path("template.csv", views.sample_csv, name="sample_csv"),
    path("my-results/", views.my_results, name="my_results"),
    path("report/<int:student_id>/<int:term_id>.pdf", views.report_card_pdf, name="report_card"),
    path("transcript/<int:student_id>.pdf", views.transcript_pdf, name="transcript"),
    path("broadsheet/", views.broadsheet, name="broadsheet"),
]
