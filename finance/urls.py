from django.urls import path
from . import views

app_name = "finance"
urlpatterns = [path("receipt/<int:pk>.pdf", views.receipt, name="receipt")]
