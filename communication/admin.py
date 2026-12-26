from django.contrib import admin
from .models import Notice, DirectMessage, SMSLog


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ("title", "audience", "department", "is_event", "is_active", "created_at")
    list_filter = ("audience", "is_active", "is_event", "department")
    search_fields = ("title", "body")

    def save_model(self, request, obj, form, change):
        if not obj.created_by:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(DirectMessage)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "sender", "recipient", "is_read", "sent_at")
    autocomplete_fields = ("sender", "recipient")


@admin.register(SMSLog)
class SMSAdmin(admin.ModelAdmin):
    list_display = ("phone", "recipient_name", "status", "created_at")
    list_filter = ("status",)
