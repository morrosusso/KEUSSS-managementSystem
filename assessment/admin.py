from django.contrib import admin
from .models import Result, ReportCard, ResultUploadLog


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ("student", "subject", "term", "ca_score", "exam_score", "total", "grade", "moderated")
    list_filter = ("term", "subject", "moderated", "student__current_class")
    search_fields = ("student__student_id", "student__user__first_name", "student__user__last_name")
    autocomplete_fields = ("student",)
    actions = ["mark_moderated"]

    def save_model(self, request, obj, form, change):
        obj.entered_by = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="Mark scripts as moderated")
    def mark_moderated(self, request, qs):
        qs.update(moderated=True)


@admin.register(ReportCard)
class ReportCardAdmin(admin.ModelAdmin):
    list_display = ("student", "term", "is_published")
    list_filter = ("term", "is_published", "student__current_class")
    autocomplete_fields = ("student",)
    actions = ["publish", "unpublish"]

    @admin.action(description="Publish selected report cards (students can download)")
    def publish(self, request, qs):
        qs.update(is_published=True)

    @admin.action(description="Unpublish selected report cards")
    def unpublish(self, request, qs):
        qs.update(is_published=False)


@admin.register(ResultUploadLog)
class UploadLogAdmin(admin.ModelAdmin):
    list_display = ("at", "uploaded_by", "term", "created", "updated")
