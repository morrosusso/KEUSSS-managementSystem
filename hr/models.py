from django.conf import settings
from django.db import models
from django.utils import timezone
from academics.models import Department

User = settings.AUTH_USER_MODEL


class StaffProfile(models.Model):
    QUALS = [("MASTERS", "Master's degree"), ("BACHELORS", "Bachelor's degree"), ("HTC", "HTC only"),
             ("HTC_PTC", "HTC + PTC"), ("PTC", "PTC only"), ("MULTI", "Multi-qualification (HTC + B.Ed + etc.)"),
             ("NONE", "Not applicable")]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_profile")
    staff_number = models.CharField(max_length=20, blank=True)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    qualification = models.CharField(max_length=10, choices=QUALS, default="NONE")
    qualification_details = models.CharField(max_length=200, blank=True)
    date_joined = models.DateField(null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    emergency_contact = models.CharField(max_length=150, blank=True)

    def __str__(self):
        return f"Profile: {self.user}"


class PostingHistory(models.Model):
    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name="postings")
    school = models.CharField(max_length=200)
    position = models.CharField(max_length=100, blank=True)
    from_date = models.DateField(null=True, blank=True)
    to_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-from_date"]
        verbose_name_plural = "posting histories"

    def __str__(self):
        return f"{self.staff} @ {self.school}"


class DutyRoster(models.Model):
    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name="duties")
    duty = models.CharField(max_length=150, help_text="e.g. Night watch, Block A cleaning, Gate duty")
    date = models.DateField(default=timezone.localdate)
    shift = models.CharField(max_length=40, blank=True, help_text="Morning / Evening / Night")
    location = models.CharField(max_length=100, blank=True)
    supervisor_comment = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.staff} – {self.duty} {self.date}"


class StaffAttendance(models.Model):
    STATUS = [("P", "Present"), ("A", "Absent"), ("L", "Late"), ("LV", "On leave")]
    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name="attendance_log")
    date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=2, choices=STATUS, default="P")
    time_in = models.TimeField(null=True, blank=True)
    remarks = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["-date"]
        unique_together = ("staff", "date")
        verbose_name_plural = "staff attendance"

    def __str__(self):
        return f"{self.staff} {self.date} {self.status}"


class LeaveRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.CharField(max_length=60, help_text="Annual, Sick, Maternity ...")
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.staff} {self.leave_type} ({self.get_status_display()})"


class PerformanceEvaluation(models.Model):
    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name="evaluations")
    evaluator = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    period = models.CharField(max_length=40, help_text="e.g. 2026/2027 Term 1")
    score = models.PositiveSmallIntegerField(help_text="1-100")
    comments = models.TextField(blank=True)
    date = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.staff} {self.period} {self.score}"
