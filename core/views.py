from decimal import Decimal
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum, Q
from django.http import Http404
from django.shortcuts import render, redirect
from django.utils import timezone
from academics.models import Term, TimetableSlot, TeacherAssignment, LessonNote
from assessment.models import Result
from cluster.models import ClusterReport, ICTAsset
from communication.models import Notice, DirectMessage
from finance.models import Invoice, Payment, Expenditure
from hr.models import StaffAttendance, LeaveRequest, DutyRoster, StaffProfile
from students.models import Student, AttendanceRecord, DisciplineRecord, Application
from .models import SchoolSettings

User = get_user_model()


def home(request):
    s = SchoolSettings.get()
    return render(request, "core/home.html", {"apps_open": s.applications_open,
                                              "notices": Notice.objects.filter(is_active=True, audience="ALL")[:5]})


def notices_for(user):
    qs = Notice.objects.filter(is_active=True).filter(Q(expires_on__isnull=True) | Q(expires_on__gte=timezone.localdate()))
    aud = {"ALL"}
    if user.role == "STUDENT":
        aud.add("STUDENTS")
    elif user.role == "PARENT":
        aud.add("PARENTS")
    elif user.role != "APPLICANT":
        aud.add("STAFF")
        aud.add("TEACHERS" if user.is_teaching else "NONTEACHING")
    if user.is_superuser:
        return qs
    return qs.filter(audience__in=aud)


@login_required
def dashboard(request):
    u, today = request.user, timezone.localdate()
    if u.role == "APPLICANT":
        return redirect("students:applicant_dashboard")
    if u.role == "CLUSTER_MONITOR":
        return redirect("core:reports")
    ctx = {"notices": notices_for(u)[:6], "today": today, "term": Term.current(),
           "unread": DirectMessage.objects.filter(recipient=u, is_read=False).count()}
    role = u.role
    if u.is_superuser or role in ("PRINCIPAL", "VICE_PRINCIPAL", "SENIOR_TEACHER", "SECRETARY", "IT_SUPPORT"):
        ctx["kind"] = "management"
        ctx["stats"] = {
            "students": Student.objects.filter(status="ACTIVE").count(),
            "staff": User.objects.filter(is_active=True).exclude(role__in=["STUDENT", "PARENT", "APPLICANT", "CLUSTER_MONITOR"]).count(),
            "pending": Application.objects.filter(status="PENDING").count(),
            "notes_pending": LessonNote.objects.filter(status="SUBMITTED").count(),
            "leave_pending": LeaveRequest.objects.filter(status="PENDING").count(),
            "absent_today": AttendanceRecord.objects.filter(date=today, status="A").count(),
            "present_today": AttendanceRecord.objects.filter(date=today, status__in=["P", "L"]).count(),
            "staff_absent": StaffAttendance.objects.filter(date=today, status="A").count(),
            "flagged": DisciplineRecord.objects.filter(flagged=True).count(),
            "collected": Payment.objects.aggregate(t=Sum("amount"))["t"] or 0,
            "spent": Expenditure.objects.aggregate(t=Sum("amount"))["t"] or 0,
        }
        ctx["by_grade"] = Student.objects.filter(status="ACTIVE").values("current_class__grade").annotate(n=Count("id")).order_by("current_class__grade")
    elif role == "BURSAR":
        ctx["kind"] = "bursar"
        billed = Invoice.objects.aggregate(t=Sum("amount"))["t"] or Decimal("0")
        paid = Payment.objects.aggregate(t=Sum("amount"))["t"] or Decimal("0")
        ctx["fin"] = {"billed": billed, "paid": paid, "outstanding": billed - paid,
                      "spent": Expenditure.objects.aggregate(t=Sum("amount"))["t"] or 0}
        ctx["recent_payments"] = Payment.objects.select_related("invoice__student__user")[:8]
    elif role in ("TEACHER",):
        ctx["kind"] = "teacher"
        ctx["slots"] = TimetableSlot.objects.filter(teacher=u).select_related("school_class", "subject")
        ctx["assignments"] = TeacherAssignment.objects.filter(teacher=u).select_related("school_class", "subject")
        ctx["my_notes"] = LessonNote.objects.filter(teacher=u)[:5]
    elif role == "STUDENT" or role == "PARENT":
        ctx["kind"] = "family"
        kids = [u.student_profile] if hasattr(u, "student_profile") else (
            list(u.parent_profile.children.all()) if hasattr(u, "parent_profile") else [])
        ctx["kids"] = [{"s": k, "invoices": k.invoices.all(), "balance": sum(i.balance for i in k.invoices.all()),
                        "att": k.attendance.all()[:10],
                        "absent": k.attendance.filter(status="A").count(), "present": k.attendance.filter(status__in=["P", "L"]).count()}
                       for k in kids]
        if role == "STUDENT" and hasattr(u, "student_profile") and u.student_profile.initial_password:
            ctx["must_change"] = True
    else:
        ctx["kind"] = "support"
        ctx["duties"] = DutyRoster.objects.filter(staff=u, date__gte=today)[:10]
    if role in ("VICE_PRINCIPAL", "LIBRARIAN"):
        pass
    return render(request, "core/dashboard.html", ctx)


@login_required
def reports(request):
    u = request.user
    if not (u.is_admin_permission or u.role == "CLUSTER_MONITOR"):
        raise Http404
    s = SchoolSettings.get()
    studs = Student.objects.filter(status="ACTIVE")
    gender_by_grade = list(studs.values("current_class__grade").annotate(
        total=Count("id"), male=Count("id", filter=Q(gender="M")), female=Count("id", filter=Q(gender="F"))).order_by("current_class__grade"))
    quals = list(StaffProfile.objects.values("qualification").annotate(n=Count("id")).order_by("-n"))
    qlabel = dict(StaffProfile.QUALS)
    for q in quals:
        q["label"] = qlabel.get(q["qualification"], q["qualification"])
    term = Term.current()
    perf = []
    if term:
        for r in Result.objects.filter(term=term).values("student__current_class__id").distinct():
            pass
        by_class = {}
        for r in Result.objects.filter(term=term).select_related("student__current_class"):
            c = r.student.current_class
            if c:
                d = by_class.setdefault(c, [0, 0, 0])
                d[0] += 1
                d[1] += float(r.total)
                d[2] += r.total >= s.pass_mark
        perf = sorted([{"cls": c, "avg": round(v[1] / v[0], 1), "pass": round(100 * v[2] / v[0], 1)} for c, v in by_class.items()],
                      key=lambda x: -x["avg"])
    ctx = {
        "gender_by_grade": gender_by_grade, "quals": quals, "perf": perf, "term": term,
        "sen": studs.filter(is_sen=True).count(), "total": studs.count(),
        "staff_total": User.objects.filter(is_active=True).exclude(role__in=["STUDENT", "PARENT", "APPLICANT", "CLUSTER_MONITOR"]).count(),
        "fees_billed": Invoice.objects.aggregate(t=Sum("amount"))["t"] or 0,
        "fees_paid": Payment.objects.aggregate(t=Sum("amount"))["t"] or 0,
        "cluster_reports": ClusterReport.objects.filter(submitted=True)[:10],
        "ict": ICTAsset.objects.all(),
    }
    return render(request, "core/reports.html", ctx)


@login_required
def notice_board(request):
    return render(request, "core/notices.html", {"notices": notices_for(request.user)})


@login_required
def inbox(request):
    if request.method == "POST":
        to = User.objects.filter(username__iexact=request.POST.get("to", "").strip()).first()
        if not to:
            messages.error(request, "No user with that username.")
        elif not request.user.is_school_staff and not to.is_school_staff:
            messages.error(request, "You can only send messages to school staff.")
        else:
            DirectMessage.objects.create(sender=request.user, recipient=to, subject=request.POST.get("subject", "")[:200],
                                         body=request.POST.get("body", ""))
            messages.success(request, "Message sent.")
        return redirect("core:inbox")
    msgs = DirectMessage.objects.filter(recipient=request.user).select_related("sender")
    unread_ids = list(msgs.filter(is_read=False).values_list("pk", flat=True))
    resp = render(request, "core/inbox.html", {"msgs": msgs, "sent": DirectMessage.objects.filter(sender=request.user)[:20],
                                                "unread_ids": unread_ids})
    DirectMessage.objects.filter(pk__in=unread_ids).update(is_read=True)
    return resp
