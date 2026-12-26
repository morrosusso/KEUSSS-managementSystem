from django.contrib import admin
from .models import ClusterReport, ICTAsset


@admin.register(ClusterReport)
class ClusterReportAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "week_of", "submitted")
    list_filter = ("kind", "submitted")

    def save_model(self, request, obj, form, change):
        if not obj.created_by:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


admin.site.register(ICTAsset)
