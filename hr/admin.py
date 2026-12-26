from django.contrib import admin
from .models import *


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "staff_number", "department", "qualification", "date_joined")
    list_filter = ("qualification", "department")
    search_fields = ("user__first_name", "user__last_name", "staff_number")
    autocomplete_fields = ("user",)


@admin.register(PostingHistory)
class PostingAdmin(admin.ModelAdmin):
    list_display = ("staff", "school", "position", "from_date", "to_date")
    autocomplete_fields = ("staff",)


@admin.register(DutyRoster)
class DutyAdmin(admin.ModelAdmin):
    list_display = ("staff", "duty", "date", "shift", "location")
    list_filter = ("date", "shift", "staff__role")
    autocomplete_fields = ("staff",)


@admin.register(StaffAttendance)
class StaffAttendanceAdmin(admin.ModelAdmin):
    list_display = ("staff", "date", "status", "time_in")
    list_filter = ("status", "date", "staff__role")
    autocomplete_fields = ("staff",)


@admin.register(LeaveRequest)
class LeaveAdmin(admin.ModelAdmin):
    list_display = ("staff", "leave_type", "start_date", "end_date", "status")
    list_filter = ("status",)
    autocomplete_fields = ("staff",)
    actions = ["approve", "reject"]

    @admin.action(description="Approve selected leave")
    def approve(self, request, qs):
        qs.update(status="APPROVED", decided_by=request.user)

    @admin.action(description="Reject selected leave")
    def reject(self, request, qs):
        qs.update(status="REJECTED", decided_by=request.user)


@admin.register(PerformanceEvaluation)
class EvalAdmin(admin.ModelAdmin):
    list_display = ("staff", "period", "score", "evaluator", "date")
    autocomplete_fields = ("staff",)
