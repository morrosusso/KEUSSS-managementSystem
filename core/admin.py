from django.contrib import admin
from .models import SchoolSettings


@admin.register(SchoolSettings)
class SchoolSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ("School", {"fields": ("school_name", "motto", "address", "phone", "email", "logo", "hero_image", "about", "theme_color", "system_version")}),
        ("Admissions (toggle on/off here)", {"fields": ("admissions_open", "admissions_opens_on", "admissions_closes_on", "admissions_message")}),
        ("Library", {"fields": ("library_fine_per_day", "library_loan_days")}),
        ("Assessment", {"fields": ("pass_mark",)}),
    )
    list_display = ("school_name", "admissions_open", "system_version")

    def has_add_permission(self, request):
        return not SchoolSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
