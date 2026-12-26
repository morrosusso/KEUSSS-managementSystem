from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from django.utils import timezone
from core.models import SchoolSettings
from .forms import ApplicantSignupForm, ApplicationForm, DocumentForm
from .models import Application, ApplicantDocument, Student, AttendanceRecord
from .pdf import letters_pdf, application_summary_pdf
from .placement import apply_placement

User = get_user_model()


def apply(request):
    s = SchoolSettings.get()
    if not s.applications_open:
        return render(request, "students/closed.html", {"message": s.admissions_message}, status=403)
    form = ApplicantSignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        parts = d["full_name"].strip().split(" ", 1)
        user = User.objects.create_user(username=d["email"], email=d["email"], password=d["password"],
                                        first_name=parts[0], last_name=parts[1] if len(parts) > 1 else "",
                                        role="APPLICANT", gender=d["gender"])
        Application.objects.create(user=user, applicant_password_hash=user.password)
        login(request, user, backend="accounts.backends.CaseInsensitiveModelBackend")
        messages.success(request, "Account created. Complete your application below.")
        return redirect("students:applicant_dashboard")
    return render(request, "students/apply.html", {"form": form})


def _results_uploaded(app):
    return app.documents.filter(label__icontains="result").exists()


@login_required
def applicant_dashboard(request):
    app = Application.objects.filter(user=request.user).first()
    if app is None:
        return redirect("core:dashboard")
    s = SchoolSettings.get()
    locked = app.status in (Application.Status.ACCEPTED,)
    form = ApplicationForm(instance=app)
    docform = DocumentForm()
    if request.method == "POST" and not locked:
        if "upload_doc" in request.POST:
            docform = DocumentForm(request.POST, request.FILES)
            if docform.is_valid():
                doc = docform.save(commit=False)
                doc.application = app
                doc.save()
                messages.success(request, "Document uploaded.")
                return redirect("students:applicant_dashboard")
        else:
            form = ApplicationForm(request.POST, request.FILES, instance=app)
            if form.is_valid():
                submitting = "submit" in request.POST
                a = form.save(commit=False)
                for field, label in (("results_file", "Results (WASSCE / WAEC / school report)"),
                                     ("birth_certificate", "Birth certificate"), ("other_file", "Supporting document")):
                    f = form.cleaned_data.get(field)
                    if f:
                        ApplicantDocument.objects.create(application=app, label=label, file=f)
                problems = []
                if submitting:
                    if not s.applications_open and a.status == Application.Status.DRAFT:
                        problems.append("Applications are now closed; you can no longer submit.")
                    for ok, msg in ((a.date_of_birth, "Date of birth is required."),
                                    (a.guardian_name, "Guardian name is required."),
                                    (a.guardian_phone, "Guardian phone is required.")):
                        if not ok:
                            problems.append(msg)
                    if a.applying_for_grade >= 10:
                        if a.aggregate is None:
                            problems.append("Enter your aggregate (grades 10-12).")
                        if not _results_uploaded(app):
                            problems.append("Upload your exam results (PDF, PNG or JPG) before submitting.")
                if problems:
                    a.save()
                    for m in problems:
                        messages.error(request, m)
                    return redirect("students:applicant_dashboard")
                if submitting:
                    a.status = Application.Status.PENDING
                    a.submitted_at = timezone.now()
                a.save()
                if submitting:
                    apply_placement(a)
                messages.success(request, "Application submitted. The school will review it." if submitting else "Saved.")
                return redirect("students:applicant_dashboard")
    return render(request, "students/applicant_dashboard.html", {"app": app, "form": form, "docform": docform, "locked": locked})


@login_required
def delete_document(request, pk):
    doc = get_object_or_404(ApplicantDocument, pk=pk, application__user=request.user)
    if request.method == "POST" and doc.application.status != Application.Status.ACCEPTED:
        doc.delete()
    return redirect("students:applicant_dashboard")


@login_required
def application_summary(request):
    app = get_object_or_404(Application, user=request.user)
    r = HttpResponse(application_summary_pdf(app), content_type="application/pdf")
    r["Content-Disposition"] = 'attachment; filename="application_summary.pdf"'
    return r


def _can_letters(u):
    if not u.is_authenticated:
        return False
    return u.is_superuser or (u.is_staff and (u.is_admin_permission or u.has_perm("students.view_student")
                                              or u.has_perm("students.change_application")))


def _denied(request):
    return render(request, "students/letter_denied.html", {"who": request.user}, status=403)


@login_required
def letter_ready(request):
    if not _can_letters(request.user):
        return _denied(request)
    ids = request.session.get("letter_ids", [])
    return render(request, "students/letter_ready.html", {"ids": ids, "after": request.session.pop("after_letter", None)})


@login_required
def acceptance_letter(request):
    if not _can_letters(request.user):
        return _denied(request)
    ids = request.session.pop("letter_ids", None)
    if ids is None:
        ids = [int(i) for i in request.GET.get("ids", "").split(",") if i.isdigit()]
    studs = list(Student.objects.filter(pk__in=ids))
    if not studs:
        raise Http404
    r = HttpResponse(letters_pdf(studs, request.build_absolute_uri("/").rstrip("/")), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="acceptance_letter_{studs[0].student_id}.pdf"'
    return r


@login_required
def mark_attendance(request):
    from academics.models import SchoolClass
    u = request.user
    if not (u.is_school_staff and (u.is_teaching or u.is_superuser)):
        raise Http404
    classes = SchoolClass.objects.all() if u.is_admin_permission else SchoolClass.objects.filter(
        Q(assignments__teacher=u) | Q(class_teacher=u)).distinct()
    cid = request.GET.get("class") or request.POST.get("class")
    klass = classes.filter(pk=cid).first() if cid else None
    today = timezone.localdate()
    students = Student.objects.filter(current_class=klass, status="ACTIVE") if klass else []
    if request.method == "POST" and klass:
        for st in students:
            AttendanceRecord.objects.update_or_create(
                student=st, date=today,
                defaults={"status": request.POST.get(f"s{st.pk}", "P"), "marked_by": u})
        messages.success(request, f"Attendance saved for {klass} – {today}.")
        return redirect(f"/students/attendance/?class={klass.pk}")
    existing = {a.student_id: a.status for a in AttendanceRecord.objects.filter(date=today, student__in=students)} if klass else {}
    rows = [(s, existing.get(s.pk, "P")) for s in students]
    return render(request, "students/attendance.html", {"classes": classes, "klass": klass, "rows": rows, "today": today})


def check_status(request):
    """Applicants (accepted or not) check their result without logging in: email + the password they registered with."""
    from django.contrib.auth.hashers import check_password
    ctx = {"checked": False}
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        pw = request.POST.get("password", "")
        app = Application.objects.filter(user__email__iexact=email).exclude(applicant_password_hash="").first()
        if app and check_password(pw, app.applicant_password_hash):
            ctx.update(checked=True, app=app)
            st = Student.objects.filter(application=app).first()
            if st:
                request.session["applicant_letter_sid"] = st.pk
                ctx["student"] = st
        else:
            ctx["error"] = "Email or password not correct."
    return render(request, "students/check_status.html", ctx)


def applicant_letter(request):
    sid = request.session.get("applicant_letter_sid")
    st = Student.objects.filter(pk=sid).first() if sid else None
    if not st:
        raise Http404
    r = HttpResponse(letters_pdf([st], request.build_absolute_uri("/").rstrip("/")), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="admission_letter_{st.student_id}.pdf"'
    return r


@login_required
def my_letter(request):
    st = getattr(request.user, "student_profile", None)
    if not st:
        raise Http404
    r = HttpResponse(letters_pdf([st], request.build_absolute_uri("/").rstrip("/")), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="admission_letter_{st.student_id}.pdf"'
    return r
