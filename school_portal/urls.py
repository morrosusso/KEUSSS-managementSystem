from django.contrib import admin
from django.urls import include, path, re_path
from django.conf import settings
from core.views_public import protected_media

admin.site.site_header = f"{settings.SCHOOL_NAME} – Administration"
admin.site.site_title = "School Admin"
admin.site.index_title = "Control Panel – manage everything here"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("students/", include("students.urls")),
    path("assessment/", include("assessment.urls")),
    path("finance/", include("finance.urls")),
    path("", include("core.urls")),
    re_path(r"^media/(?P<path>.*)$", protected_media),
]
