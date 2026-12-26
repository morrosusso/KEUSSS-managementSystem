from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from academics.models import Term
from core.models import SchoolSettings
from students.pdf import _header
from .models import Result


def _grid(rows, widths=None):
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                           ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    return t


def report_card(student, term, card):
    s = SchoolSettings.get()
    ss = getSampleStyleSheet()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm)
    rows = [["Subject", "CA /40", "Exam /60", "Total", "Grade", "Remark"]]
    tot = []
    for r in Result.objects.filter(student=student, term=term).select_related("subject"):
        rows.append([r.subject.name, r.ca_score, r.exam_score, r.total, r.grade, r.remark])
        tot.append(float(r.total))
    st = _header(s, ss) + [Paragraph(f"TERM REPORT CARD – {term}", ss["Heading2"]),
          Paragraph(f"<b>{student.full_name}</b> · ID {student.student_id} · Class {student.current_class or '-'}", ss["Normal"]),
          Spacer(1, 8), _grid(rows)]
    if tot:
        st += [Spacer(1, 8), Paragraph(f"Average: <b>{sum(tot) / len(tot):.1f}</b>", ss["Normal"])]
    if card:
        st += [Paragraph(f"Class teacher: {card.teacher_comment or '-'}", ss["Normal"]),
               Paragraph(f"Principal: {card.principal_comment or '-'}", ss["Normal"])]
    doc.build(st)
    return buf.getvalue()


def transcript(student):
    s = SchoolSettings.get()
    ss = getSampleStyleSheet()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm)
    st = _header(s, ss) + [Paragraph("OFFICIAL TRANSCRIPT", ss["Heading2"]),
          Paragraph(f"<b>{student.full_name}</b> · ID {student.student_id}", ss["Normal"]), Spacer(1, 8)]
    for term in Term.objects.filter(result__student=student).distinct().order_by("session__name", "name"):
        rows = [["Subject", "CA", "Exam", "Total", "Grade"]]
        for r in Result.objects.filter(student=student, term=term).select_related("subject"):
            rows.append([r.subject.name, r.ca_score, r.exam_score, r.total, r.grade])
        st += [Paragraph(str(term), ss["Heading4"]), _grid(rows), Spacer(1, 8)]
    doc.build(st)
    return buf.getvalue()
