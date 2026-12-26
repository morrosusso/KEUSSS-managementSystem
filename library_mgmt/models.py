from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone

User = settings.AUTH_USER_MODEL


class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=150, blank=True)
    isbn = models.CharField(max_length=20, blank=True)
    category = models.CharField(max_length=80, blank=True)
    copies = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["title"]

    @property
    def available(self):
        return self.copies - self.loans.filter(returned_on__isnull=True).count()

    def __str__(self):
        return self.title


class BorrowRecord(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="loans")
    borrower = models.ForeignKey(User, on_delete=models.CASCADE, related_name="loans")
    borrowed_on = models.DateField(default=timezone.localdate)
    due_on = models.DateField(blank=True, null=True)
    returned_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-borrowed_on"]

    def save(self, *a, **k):
        if not self.due_on:
            from core.models import SchoolSettings
            self.due_on = self.borrowed_on + timedelta(days=SchoolSettings.get().library_loan_days)
        super().save(*a, **k)

    @property
    def is_overdue(self):
        return not self.returned_on and timezone.localdate() > self.due_on

    @property
    def fine(self):
        from core.models import SchoolSettings
        end = self.returned_on or timezone.localdate()
        days = (end - self.due_on).days
        return SchoolSettings.get().library_fine_per_day * days if days > 0 else Decimal("0")

    def __str__(self):
        return f"{self.book} → {self.borrower}"
