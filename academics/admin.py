from django.contrib import admin
from .models import *


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "head")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "department")
    list_filter = ("department",)
    search_fields = ("code", "name")


class TermInline(admin.TabularInline):
    model = Term
    extra = 0


@admin.register(AcademicSession)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("name", "is_current")
    inlines = [TermInline]


@admin.register(Term)
class TermAdmin(admin.ModelAdmin):
    list_display = ("__str__", "start_date", "end_date", "is_current")


@admin.register(SchoolClass)
class SchoolClassAdmin(admin.ModelAdmin):
    list_display = ("name", "grade", "track", "section", "capacity", "class_teacher")
    list_filter = ("grade", "track")


@admin.register(TeacherAssignment)
class TeacherAssignmentAdmin(admin.ModelAdmin):
    list_display = ("teacher", "subject", "school_class")
    list_filter = ("school_class__grade", "subject__department")
    autocomplete_fields = ("teacher",)


@admin.register(TimetableSlot)
class TimetableSlotAdmin(admin.ModelAdmin):
    list_display = ("school_class", "day", "period", "subject", "teacher", "room")
    list_filter = ("day", "school_class__grade", "teacher")


@admin.register(ExamTimetable)
class ExamTimetableAdmin(admin.ModelAdmin):
    list_display = ("term", "school_class", "subject", "date", "venue")
    list_filter = ("term", "school_class__grade")


@admin.register(Syllabus)
class SyllabusAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "grade")


@admin.register(SchemeOfWork)
class SchemeAdmin(admin.ModelAdmin):
    list_display = ("subject", "school_class", "term", "week", "topic", "covered")
    list_filter = ("term", "covered", "subject")


@admin.register(LessonNote)
class LessonNoteAdmin(admin.ModelAdmin):
    list_display = ("topic", "teacher", "subject", "school_class", "week", "status")
    list_filter = ("status", "term", "subject")
    actions = ["approve", "reject"]

    @admin.action(description="Approve selected lesson notes")
    def approve(self, request, qs):
        qs.update(status="APPROVED", reviewed_by=request.user)

    @admin.action(description="Mark selected as needing revision")
    def reject(self, request, qs):
        qs.update(status="REJECTED", reviewed_by=request.user)
