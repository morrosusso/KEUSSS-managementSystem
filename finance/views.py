from io import BytesIO
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from core.models import SchoolSettings
from .models import Payment


@login_required
def receipt(request, pk):
    p = get_object_or_404(Payment, pk=pk)
    u, st = request.user, p.invoice.student
    ok = u.is_superuser or u.role in ("BURSAR", "PRINCIPAL", "SECRETARY") or st.user_id == u.id or \
        (hasattr(u, "parent_profile") and u.parent_profile.children.filter(pk=st.pk).exists())
    if not ok:
        raise Http404
    s, ss, buf = SchoolSettings.get(), getSampleStyleSheet(), BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A5)
    doc.build([Paragraph(s.school_name, ss["Title"]), Paragraph(f"OFFICIAL RECEIPT {p.receipt_no}", ss["Heading3"]),
               Paragraph(f"Date: {p.date}", ss["Normal"]), Spacer(1, 8),
               Paragraph(f"Received from: <b>{st.full_name}</b> ({st.student_id})", ss["Normal"]),
               Paragraph(f"For: {p.invoice.fee_type.name}", ss["Normal"]),
               Paragraph(f"Amount: <b>{p.amount}</b> ({p.get_method_display()})", ss["Normal"]),
               Paragraph(f"Balance on invoice: {p.invoice.balance}", ss["Normal"]),
               Spacer(1, 16), Paragraph(f"Received by: {p.received_by or '-'}", ss["Normal"])])
    r = HttpResponse(buf.getvalue(), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="{p.receipt_no}.pdf"'
    return r
