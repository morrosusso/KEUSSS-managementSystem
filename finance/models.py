from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from academics.models import Term, AcademicSession
from students.models import Student

User = settings.AUTH_USER_MODEL


class FeeType(models.Model):
    name = models.CharField(max_length=100, help_text="Tuition, PTA levy, Uniform, Library fine ...")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    grade = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Leave empty for all grades")
    description = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"{self.name} ({self.amount})"


class Invoice(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="invoices")
    fee_type = models.ForeignKey(FeeType, on_delete=models.PROTECT)
    term = models.ForeignKey(Term, null=True, blank=True, on_delete=models.SET_NULL)
    amount = models.DecimalField(max_digits=10, decimal_places=2, blank=True)
    due_date = models.DateField(null=True, blank=True)
    created = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-created"]

    def save(self, *a, **k):
        if self.amount is None:
            self.amount = self.fee_type.amount
        super().save(*a, **k)

    @property
    def paid(self):
        return self.payments.aggregate(t=Sum("amount"))["t"] or Decimal("0")

    @property
    def balance(self):
        return self.amount - self.paid

    def __str__(self):
        return f"INV{self.pk} {self.student.student_id} {self.fee_type.name}"


class Payment(models.Model):
    METHODS = [("CASH", "Cash"), ("BANK", "Bank deposit"), ("MOBILE", "Mobile money"), ("OTHER", "Other")]
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField(default=timezone.localdate)
    method = models.CharField(max_length=8, choices=METHODS, default="CASH")
    receipt_no = models.CharField(max_length=20, unique=True, blank=True, editable=False)
    received_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-date", "-id"]

    def save(self, *a, **k):
        super().save(*a, **k)
        if not self.receipt_no:
            self.receipt_no = f"RCT{self.pk:06d}"
            super().save(update_fields=["receipt_no"])

    def __str__(self):
        return self.receipt_no or f"Payment {self.pk}"


class Expenditure(models.Model):
    date = models.DateField(default=timezone.localdate)
    category = models.CharField(max_length=100)
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.category} {self.amount}"


class Budget(models.Model):
    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE)
    category = models.CharField(max_length=100)
    allocated = models.DecimalField(max_digits=12, decimal_places=2)
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        unique_together = ("session", "category")

    def __str__(self):
        return f"{self.session} {self.category}"
