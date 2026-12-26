from django.contrib import admin, messages
from django.http import HttpResponse
from students.models import Student
from .models import *


@admin.register(FeeType)
class FeeTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "amount", "grade")
    actions = ["generate_invoices"]

    @admin.action(description="Generate invoices for all active students (matching grade) – current term")
    def generate_invoices(self, request, qs):
        from academics.models import Term
        term, n = Term.current(), 0
        for ft in qs:
            studs = Student.objects.filter(status="ACTIVE")
            if ft.grade:
                studs = studs.filter(current_class__grade=ft.grade)
            for s in studs:
                _, c = Invoice.objects.get_or_create(student=s, fee_type=ft, term=term, defaults={"amount": ft.amount})
                n += c
        messages.success(request, f"{n} invoice(s) created.")


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("receipt_no",)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("__str__", "term", "amount", "paid", "balance", "due_date")
    list_filter = ("term", "fee_type", "student__current_class__grade")
    search_fields = ("student__student_id", "student__user__first_name", "student__user__last_name")
    autocomplete_fields = ("student",)
    inlines = [PaymentInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("receipt_no", "invoice", "amount", "date", "method")
    list_filter = ("method", "date")
    search_fields = ("receipt_no", "invoice__student__student_id")

    def save_model(self, request, obj, form, change):
        if not obj.received_by:
            obj.received_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Expenditure)
class ExpenditureAdmin(admin.ModelAdmin):
    list_display = ("date", "category", "description", "amount", "approved_by")
    list_filter = ("category", "date")


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("session", "category", "allocated")
