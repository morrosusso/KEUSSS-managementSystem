from django.conf import settings
from django.db import models
from django.utils import timezone

User = settings.AUTH_USER_MODEL


class Committee(models.Model):
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.name


class PTAMember(models.Model):
    name = models.CharField(max_length=150)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, help_text="Optional linked parent account")
    phone = models.CharField(max_length=30, blank=True)
    committee = models.ForeignKey(Committee, null=True, blank=True, on_delete=models.SET_NULL, related_name="members")
    position = models.CharField(max_length=80, blank=True, help_text="Chairperson, Secretary, Member ...")
    joined = models.DateField(default=timezone.localdate)

    def __str__(self):
        return self.name


class PTAMeeting(models.Model):
    title = models.CharField(max_length=200)
    date = models.DateField()
    minutes = models.TextField(blank=True)
    minutes_file = models.FileField(upload_to="pta/minutes/", blank=True, null=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.title} ({self.date})"


class PTAProject(models.Model):
    name = models.CharField(max_length=200)
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=12, choices=[("PLANNED", "Planned"), ("ONGOING", "Ongoing"), ("DONE", "Completed")], default="PLANNED")
    progress = models.PositiveSmallIntegerField(default=0, help_text="0-100 %")
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.name


class PTATransaction(models.Model):
    date = models.DateField(default=timezone.localdate)
    kind = models.CharField(max_length=7, choices=[("INCOME", "Income"), ("EXPENSE", "Expense")])
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=255)
    project = models.ForeignKey(PTAProject, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.kind} {self.amount}"
