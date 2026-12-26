import csv, io
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Q
from django.http import HttpResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from academics.models import Term, SchoolClass, Subject
from students.models import Student
from .models import Result, ReportCard, ResultUploadLog, grade_for
from . import pdf


def _can_enter(u):
    return u.is_authenticated and u.is_school_staff and (u.is_teaching or u.is_superuser)


def _my_classes(u):
    if u.is_admin_permission:
        return SchoolClass.objects.all()
    return SchoolClass.objects.filter(Q(assignments__teacher=u) | Q(class_teacher=u)).distinct()


@login_required
def upload_results(request):
    if not _can_enter(request.user):
        raise Http404
    terms = Term.objects.all()
    report = None
    if request.method == "POST" and request.FILES.get("csv_file"):
        term = get_object_or_404(Term, pk=request.POST.get("term"))
        text = request.FILES["csv_file"].read().decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        reader.fieldnames = [(f or "").strip().lower() for f in (reader.fieldnames or [])]
        need = {"student_id", "subject_code", "ca_score", "exam_score"}
        if not need.issubset(set(reader.fieldnames)):
            messages.error(request, "CSV must have columns: student_id, subject_code, ca_score, exam_score")
        else:
            created = updated = 0
            errors = []
            mine = _my_classes(request.user)
            allowed = None if request.user.is_admin_permission else {
                (a.school_class_id, a.subject_id) for a in request.user.assignments.all()}
            led = set(mine.filter(class_teacher=request.user).values_list("pk", flat=True)) if allowed is not None else set()
            for n, row in enumerate(reader, start=2):
                sid = (row["student_id"] or "").strip()
                code = (row["subject_code"] or "").strip()
                try:
                    ca, ex = Decimal(row["ca_score"].strip()), Decimal(row["exam_score"].strip())
                    if not (0 <= ca <= 40) or not (0 <= ex <= 60):
                        raise ValueError
                except (InvalidOperation, ValueError, AttributeError):
                    errors.append(f"Row {n}: invalid score (CA 0-40, Exam 0-60)")
                    continue
                st = Student.objects.filter(student_id=sid).first()
                sub = Subject.objects.filter(code__iexact=code).first()
                if not st:
                    errors.append(f"Row {n}: unknown student ID '{sid}'")
                    continue
                if not sub:
                    errors.append(f"Row {n}: unknown subject code '{code}'")
                    continue
                if allowed is not None and st.current_class_id not in led and (st.current_class_id, sub.pk) not in allowed:
                    errors.append(f"Row {n}: you are not assigned to teach {sub.code} in {st.current_class or 'that student\'s class'}")
                    continue
                _, c = Result.objects.update_or_create(student=st, subject=sub, term=term,
                                                       defaults={"ca_score": ca, "exam_score": ex, "entered_by": request.user})
                created += c
                updated += (not c)
            ResultUploadLog.objects.create(uploaded_by=request.user, term=term, created=created, updated=updated, errors="\n".join(errors))
            report = {"created": created, "updated": updated, "errors": errors}
    return render(request, "assessment/upload.html", {"terms": terms, "report": report, "current": Term.current()})


@login_required
def sample_csv(request):
    r = HttpResponse("student_id,subject_code,ca_score,exam_score\n2026123,MATH,32,48\n", content_type="text/csv")
    r["Content-Disposition"] = 'attachment; filename="results_template.csv"'
    return r


@login_required
def my_results(request):
    u = request.user
    st = getattr(u, "student_profile", None)
    kids = []
    if st:
        kids = [st]
    elif hasattr(u, "parent_profile"):
        kids = list(u.parent_profile.children.all())
    else:
        raise Http404
    data = []
    for s in kids:
        cards = ReportCard.objects.filter(student=s, is_published=True).select_related("term")
        blocks = []
        for c in cards:
            rs = Result.objects.filter(student=s, term=c.term).select_related("subject")
            blocks.append({"card": c, "results": rs})
        data.append({"student": s, "blocks": blocks})
    return render(request, "assessment/my_results.html", {"data": data})


def _student_access(u, student):
    if u.is_admin_permission:
        return True
    if getattr(u, "student_profile", None) == student:
        return True
    pp = getattr(u, "parent_profile", None)
    return bool(pp and pp.children.filter(pk=student.pk).exists())


@login_required
def report_card_pdf(request, student_id, term_id):
    student = get_object_or_404(Student, pk=student_id)
    term = get_object_or_404(Term, pk=term_id)
    u = request.user
    if not (_student_access(u, student) or (u.is_school_staff and u.teaches_class(student.current_class))):
        raise Http404
    card = ReportCard.objects.filter(student=student, term=term).first()
    if not request.user.is_school_staff and not (card and card.is_published):
        messages.error(request, "This report card has not been released yet.")
        return redirect("assessment:my_results")
    r = HttpResponse(pdf.report_card(student, term, card), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="report_{student.student_id}_{term.pk}.pdf"'
    return r


@login_required
def transcript_pdf(request, student_id):
    if not request.user.is_admin_permission:
        raise Http404
    student = get_object_or_404(Student, pk=student_id)
    r = HttpResponse(pdf.transcript(student), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="transcript_{student.student_id}.pdf"'
    return r


@login_required
def broadsheet(request):
    if not _can_enter(request.user):
        raise Http404
    classes = _my_classes(request.user)
    klass = classes.filter(pk=request.GET.get("class")).first()
    term = Term.objects.filter(pk=request.GET.get("term")).first() or Term.current()
    table, subjects, stats = [], [], None
    if klass and term:
        results = Result.objects.filter(student__current_class=klass, term=term).select_related("subject", "student__user")
        subjects = sorted({r.subject for r in results}, key=lambda s: s.name)
        by = {}
        for r in results:
            by.setdefault(r.student, {})[r.subject_id] = r
        for st, d in by.items():
            tots = [float(x.total) for x in d.values()]
            table.append({"student": st, "cells": [d.get(s.pk) for s in subjects], "total": sum(tots),
                          "avg": round(sum(tots) / len(tots), 1)})
        table.sort(key=lambda r: -r["total"])
        for i, r in enumerate(table, 1):
            r["pos"] = i
        from core.models import SchoolSettings
        pm = SchoolSettings.get().pass_mark
        allr = list(results)
        if allr:
            stats = {"pass_rate": round(100 * sum(1 for x in allr if x.total >= pm) / len(allr), 1), "n": len(allr), "pass_mark": pm}
    return render(request, "assessment/broadsheet.html", {"classes": classes, "terms": Term.objects.all(), "klass": klass,
                                                           "term": term, "table": table, "subjects": subjects, "stats": stats})
