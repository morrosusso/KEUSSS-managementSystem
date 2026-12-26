from django import forms
from django.contrib import admin, messages
from django.http import HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.html import format_html
from academics.models import SchoolClass
from .models import *
from .services import accept_application, random_password
from .pdf import letters_pdf
from .placement import apply_placement


class DocInline(admin.TabularInline):
    model = ApplicantDocument
    extra = 0
    fields = ("label", "file", "preview")
    readonly_fields = ("preview",)

    def preview(self, obj):
        if not obj.pk or not obj.file:
            return "-"
        url = obj.file.url
        if url.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            return format_html('<a href="{0}" target="_blank"><img src="{0}" style="max-height:120px"></a>', url)
        return format_html('<a href="{}" target="_blank">Open / download</a>', url)


class ApplicationAdminForm(forms.ModelForm):
    class Meta:
        model = Application
        fields = "__all__"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        inst = self.instance
        if inst and inst.pk and "assigned_class" in self.fields:
            qs = SchoolClass.objects.filter(grade=inst.applying_for_grade)
            if inst.applying_for_grade >= 10:
                qs = qs.filter(track=inst.applying_for_track)
            self.fields["assigned_class"].queryset = qs
            self.fields["assigned_class"].help_text = (
                f"Grade {inst.applying_for_grade} classes"
                + (f" for {inst.get_applying_for_track_display()}" if inst.applying_for_grade >= 10 else "")
                + ". Pre-filled by the placement rules; change it if you want, then set status to Accepted.")

    def clean(self):
        d = super().clean()
        if d.get("status") == Application.Status.ACCEPTED and not d.get("assigned_class"):
            raise forms.ValidationError("Choose the class to place the student in before accepting.")
        return d


class ApplicationAdmin(admin.ModelAdmin):
    form = ApplicationAdminForm
    change_form_template = "admin/students/application_change_form.html"
    list_display = ("applicant", "applying_for_grade", "applying_for_track", "aggregate", "assigned_class", "docs", "status", "submitted_at")
    list_filter = ("status", "applying_for_grade", "applying_for_track", "kind")
    search_fields = ("user__first_name", "user__last_name", "user__email", "guardian_name")
    inlines = [DocInline]
    actions = ["accept_selected", "reject_selected", "apply_rules", "letters_for_accepted"]
    readonly_fields = ("applicant", "applicant_email", "applicant_gender", "photo_preview", "submitted_at")
    fieldsets = (
        ("Applicant", {"fields": ("applicant", "applicant_email", "applicant_gender", "photo_preview", "submitted_at")}),
        ("Programme applied for", {"fields": ("kind", "applying_for_grade", "applying_for_track", "aggregate")}),
        ("Personal details", {"fields": ("date_of_birth", "place_of_birth", "nationality", "religion", "home_address", "phone", "special_needs")}),
        ("Previous school", {"fields": ("previous_school", "previous_grade")}),
        ("Guardian", {"fields": ("guardian_name", "guardian_relationship", "guardian_phone", "guardian_email", "guardian_address", "guardian_occupation")}),
        ("Decision (uploaded documents are listed below)", {"fields": ("assigned_class", "status", "review_remarks")}),
    )

    @admin.display(description="Applicant")
    def applicant(self, obj):
        return obj.full_name

    @admin.display(description="Email")
    def applicant_email(self, obj):
        return obj.user.email

    @admin.display(description="Gender")
    def applicant_gender(self, obj):
        return obj.user.get_gender_display() or "-"

    @admin.display(description="Passport photo")
    def photo_preview(self, obj):
        if obj.passport_photo:
            return format_html('<img src="{}" style="max-height:140px">', obj.passport_photo.url)
        return "-"

    @admin.display(description="Files")
    def docs(self, obj):
        return obj.documents.count()

    def save_model(self, request, obj, form, change):
        was_accepted = Application.objects.filter(pk=obj.pk, status=Application.Status.ACCEPTED).exists() if obj.pk else False
        obj.reviewed_by = request.user
        if change and "assigned_class" in form.changed_data:
            obj.placement_auto = False
        super().save_model(request, obj, form, change)
        if obj.status == Application.Status.ACCEPTED and not was_accepted:
            st = accept_application(obj, request.user)
            request.session["letter_ids"] = [st.pk]
            messages.success(request, f"Accepted. Student ID / username: {st.student_id}  Password: {st.initial_password}")

    def response_change(self, request, obj):
        nxt = None
        opts = self.model._meta
        if "_next_pending" in request.POST:
            pend = Application.objects.filter(status=Application.Status.PENDING).exclude(pk=obj.pk).order_by("submitted_at", "pk")
            nxt = pend.filter(pk__gt=obj.pk).first() or pend.first()
        target = reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[nxt.pk]) if nxt else \
            reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
        if request.session.get("letter_ids"):
            request.session["after_letter"] = target
            return HttpResponseRedirect(reverse("students:letter_ready"))
        if nxt:
            self.message_user(request, "Saved. Here is the next pending application.")
            return HttpResponseRedirect(target)
        return super().response_change(request, obj)

    @admin.action(description="Accept selected (class must already be chosen) and download letters")
    def accept_selected(self, request, qs):
        done, skipped = [], 0
        for app in qs.filter(status__in=[Application.Status.PENDING, Application.Status.DRAFT]):
            if not app.assigned_class:
                skipped += 1
                continue
            done.append(accept_application(app, request.user))
        if skipped:
            messages.warning(request, f"{skipped} application(s) skipped: no class chosen.")
        if not done:
            return None
        resp = HttpResponse(letters_pdf(done, request.build_absolute_uri("/").rstrip("/")), content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="acceptance_letters.pdf"'
        return resp

    @admin.action(description="Apply placement rules to selected (re-assign class by aggregate)")
    def apply_rules(self, request, qs):
        n = 0
        for app in qs.exclude(status=Application.Status.ACCEPTED):
            if apply_placement(app, force=True):
                n += 1
        messages.success(request, f"{n} application(s) placed by the rules.")

    @admin.action(description="Reject selected")
    def reject_selected(self, request, qs):
        qs.exclude(status=Application.Status.ACCEPTED).update(status=Application.Status.REJECTED, reviewed_by=request.user)

    @admin.action(description="Download acceptance letters for selected (accepted only)")
    def letters_for_accepted(self, request, qs):
        studs = list(Student.objects.filter(application__in=qs))
        if not studs:
            messages.warning(request, "None of the selected applications are accepted.")
            return None
        resp = HttpResponse(letters_pdf(studs, request.build_absolute_uri("/").rstrip("/")), content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="acceptance_letters.pdf"'
        return resp


@admin.register(Application)
class AllApplicationsAdmin(ApplicationAdmin):
    pass


@admin.register(SubmittedApplication)
class SubmittedApplicationAdmin(ApplicationAdmin):
    list_filter = ("applying_for_grade", "applying_for_track", "kind")

    def get_queryset(self, request):
        return super().get_queryset(request).filter(status=Application.Status.PENDING).order_by("submitted_at", "pk")

    def has_add_permission(self, request):
        return False


@admin.register(PlacementRule)
class PlacementRuleAdmin(admin.ModelAdmin):
    list_display = ("grade", "track", "min_aggregate", "max_aggregate", "target_class", "is_active", "note")
    list_filter = ("grade", "track", "is_active")
    list_editable = ("is_active",)


class DisciplineInline(admin.TabularInline):
    model = DisciplineRecord
    extra = 0


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("student_id", "full_name", "current_class", "status", "gender", "is_sen", "enrolment_year")
    list_filter = ("status", "current_class__grade", "current_class", "gender", "is_sen", "enrolment_year")
    search_fields = ("student_id", "user__first_name", "user__last_name", "guardian_name")
    readonly_fields = ("initial_password",)
    inlines = [DisciplineInline]
    actions = ["reissue_password_and_letters", "letters", "move_class_note"]

    @admin.action(description="Reissue random 6-digit password and download letters")
    def reissue_password_and_letters(self, request, qs):
        studs = list(qs)
        for s in studs:
            pw = random_password(6)
            s.user.set_password(pw)
            s.user.save()
            s.initial_password = pw
            s.save(update_fields=["initial_password"])
        resp = HttpResponse(letters_pdf(studs, request.build_absolute_uri("/").rstrip("/")), content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="new_credentials.pdf"'
        return resp

    @admin.action(description="Download acceptance letters (current password)")
    def letters(self, request, qs):
        resp = HttpResponse(letters_pdf(list(qs), request.build_absolute_uri("/").rstrip("/")), content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="letters.pdf"'
        return resp

    @admin.action(description="(To change class: open the student and use the Current class dropdown)")
    def move_class_note(self, request, qs):
        messages.info(request, "Open a student record and change 'Current class'.")


@admin.register(ParentProfile)
class ParentAdmin(admin.ModelAdmin):
    list_display = ("user", "occupation")
    filter_horizontal = ("children",)
    autocomplete_fields = ("user",)


@admin.register(DisciplineRecord)
class DisciplineAdmin(admin.ModelAdmin):
    list_display = ("student", "date", "category", "flagged")
    list_filter = ("flagged", "category")
    autocomplete_fields = ("student",)


@admin.register(AttendanceRecord)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("student", "date", "status")
    list_filter = ("status", "date", "student__current_class")
    autocomplete_fields = ("student",)
