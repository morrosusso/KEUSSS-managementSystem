from io import BytesIO
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from core.models import SchoolSettings

LOGIN_PATH = "/accounts/login/"


def _header(s, ss):
    return [Paragraph(s.school_name.upper(), ParagraphStyle("h", parent=ss["Title"], fontSize=16, textColor=colors.HexColor(s.theme_color))),
            Paragraph(f"{s.address} {('· ' + s.phone) if s.phone else ''}", ParagraphStyle("a", parent=ss["Normal"], alignment=1, fontSize=9)),
            Spacer(1, 12)]


def _table(rows, widths=(5.5 * cm, 11 * cm)):
    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                           ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return t


def letter_story(student, base_url):
    s = SchoolSettings.get()
    ss = getSampleStyleSheet()
    a = student.application
    story = _header(s, ss)
    story += [Paragraph("ADMISSION ACCEPTANCE LETTER", ParagraphStyle("t", parent=ss["Heading2"], alignment=1)),
              Paragraph(f"Date: {timezone.localdate():%d %B %Y}", ss["Normal"]), Spacer(1, 8),
              Paragraph(f"Dear <b>{student.full_name}</b>,", ss["Normal"]), Spacer(1, 6),
              Paragraph(f"We are pleased to inform you that your application has been <b>ACCEPTED</b>. You are admitted to "
                        f"<b>{student.current_class or 'a class to be announced'}</b> at {s.school_name}.", ss["Normal"]),
              Spacer(1, 10), Paragraph("<b>Your portal login details</b>", ss["Heading4"])]
    story.append(_table([
        ["Student ID (also your username)", student.student_id],
        ["Temporary password", student.initial_password or "(already changed – contact the office)"],
        ["Login page", f"{base_url}{LOGIN_PATH}"],
    ]))
    story += [Spacer(1, 4), Paragraph("Please change your password after your first login (Profile > Change password).", ss["Italic"]),
              Spacer(1, 10), Paragraph("<b>Details from your application</b>", ss["Heading4"])]
    rows = [["Full name", student.full_name], ["Gender", student.user.get_gender_display() or "-"],
            ["Class", str(student.current_class or "-")], ["Enrolment year", student.enrolment_year]]
    if a:
        rows += [["Application type", a.get_kind_display()], ["Applied for", f"Grade {a.applying_for_grade} {a.get_applying_for_track_display() if a.applying_for_track != 'NONE' else ''}"],
                 ["Date of birth", a.date_of_birth or "-"], ["Place of birth", a.place_of_birth or "-"],
                 ["Nationality", a.nationality or "-"], ["Religion", a.religion or "-"],
                 ["Home address", a.home_address or "-"], ["Phone", a.phone or "-"], ["Email", student.user.email or "-"],
                 ["Previous school", a.previous_school or "-"], ["Previous grade", a.previous_grade or "-"],
                 ["Aggregate", a.aggregate if a.aggregate is not None else "-"], ["Special needs", a.special_needs or "None"],
                 ["Guardian", a.guardian_name or "-"], ["Relationship", a.guardian_relationship or "-"],
                 ["Guardian phone", a.guardian_phone or "-"], ["Guardian email", a.guardian_email or "-"],
                 ["Guardian address", a.guardian_address or "-"], ["Guardian occupation", a.guardian_occupation or "-"]]
    story.append(_table([[k, str(v)] for k, v in rows]))
    story += [Spacer(1, 18), Paragraph("Congratulations and welcome.", ss["Normal"]), Spacer(1, 24),
              Paragraph("_______________________<br/>The Principal", ss["Normal"])]
    return story


def letters_pdf(students, base_url):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    story = []
    for i, st in enumerate(students):
        if i:
            story.append(PageBreak())
        story += letter_story(st, base_url)
    doc.build(story)
    return buf.getvalue()


def application_summary_pdf(app):
    s = SchoolSettings.get()
    ss = getSampleStyleSheet()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm)
    rows = [["Applicant", app.full_name], ["Email", app.user.email], ["Status", app.get_status_display()],
            ["Applying for", f"Grade {app.applying_for_grade} {app.get_applying_for_track_display() if app.applying_for_track != 'NONE' else ''}"],
            ["Date of birth", app.date_of_birth or "-"], ["Previous school", app.previous_school or "-"],
            ["Guardian", app.guardian_name or "-"], ["Guardian phone", app.guardian_phone or "-"],
            ["Documents uploaded", ", ".join(d.label for d in app.documents.all()) or "None"]]
    doc.build(_header(s, ss) + [Paragraph("APPLICATION SUMMARY", ss["Heading2"]), _table([[k, str(v)] for k, v in rows])])
    return buf.getvalue()
