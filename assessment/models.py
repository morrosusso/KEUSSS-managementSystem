from django.conf import settings
from django.db import models
from academics.models import Subject, Term
from students.models import Student

User = settings.AUTH_USER_MODEL

GRADE_SCALE = [(75, "A1", "Excellent"), (70, "B2", "Very good"), (65, "B3", "Good"), (60, "C4", "Credit"),
               (55, "C5", "Credit"), (50, "C6", "Credit"), (45, "D7", "Pass"), (40, "E8", "Pass"), (0, "F9", "Fail")]


def grade_for(total):
    for lo, g, r in GRADE_SCALE:
        if total >= lo:
            return g, r
    return "F9", "Fail"


class Result(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="results")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    ca_score = models.DecimalField("CA (/40)", max_digits=5, decimal_places=1, default=0)
    exam_score = models.DecimalField("Exam (/60)", max_digits=5, decimal_places=1, default=0)
    moderated = models.BooleanField(default=False, help_text="Script moderation done")
    entered_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("student", "subject", "term")
        ordering = ["student", "subject"]

    @property
    def total(self):
        return self.ca_score + self.exam_score

    @property
    def grade(self):
        return grade_for(float(self.total))[0]

    @property
    def remark(self):
        return grade_for(float(self.total))[1]

    def __str__(self):
        return f"{self.student.student_id} {self.subject.code} {self.total}"


class ReportCard(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="report_cards")
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    teacher_comment = models.CharField(max_length=255, blank=True)
    principal_comment = models.CharField(max_length=255, blank=True)
    is_published = models.BooleanField(default=False, help_text="Students/parents can download only when ticked")

    class Meta:
        unique_together = ("student", "term")

    def __str__(self):
        return f"{self.student.student_id} {self.term}"


class ResultUploadLog(models.Model):
    uploaded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    created = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    errors = models.TextField(blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at"]
