from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

User = settings.AUTH_USER_MODEL


class Track(models.TextChoices):
    NONE = "NONE", "General (Grades 7-9)"
    ARTS = "ARTS", "Arts"
    SCIENCE = "SCIENCE", "Science"
    COMMERCE = "COMMERCE", "Commerce"


class Department(models.Model):
    name = models.CharField(max_length=120, unique=True)
    head = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="headed_departments")

    def __str__(self):
        return self.name


class Subject(models.Model):
    code = models.CharField(max_length=15, unique=True)
    name = models.CharField(max_length=120)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name="subjects")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class AcademicSession(models.Model):
    name = models.CharField(max_length=20, unique=True, help_text="e.g. 2026/2027")
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-name"]

    def save(self, *a, **k):
        super().save(*a, **k)
        if self.is_current:
            AcademicSession.objects.exclude(pk=self.pk).update(is_current=False)

    def __str__(self):
        return self.name


class Term(models.Model):
    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, related_name="terms")
    name = models.CharField(max_length=30, help_text="e.g. Term 1")
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-session__name", "name"]
        unique_together = ("session", "name")

    def save(self, *a, **k):
        super().save(*a, **k)
        if self.is_current:
            Term.objects.exclude(pk=self.pk).update(is_current=False)

    def __str__(self):
        return f"{self.session} {self.name}"

    @classmethod
    def current(cls):
        return cls.objects.filter(is_current=True).first() or cls.objects.first()


class SchoolClass(models.Model):
    GRADES = [(g, f"Grade {g}") for g in range(7, 13)]
    grade = models.PositiveSmallIntegerField(choices=GRADES)
    track = models.CharField(max_length=10, choices=Track.choices, default=Track.NONE)
    section = models.CharField(max_length=5, help_text="Grades 7-9: A-F. Grades 10-12: 1-4.")
    capacity = models.PositiveIntegerField(default=45)
    class_teacher = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="classes_led")

    class Meta:
        ordering = ["grade", "track", "section"]
        unique_together = ("grade", "track", "section")
        verbose_name_plural = "school classes"

    @property
    def name(self):
        if self.track == Track.NONE:
            return f"{self.grade}{self.section}"
        return f"{self.grade} {self.get_track_display()} {self.section}"

    def clean(self):
        if self.grade <= 9 and self.track != Track.NONE:
            raise ValidationError("Grades 7-9 use no track.")
        if self.grade >= 10 and self.track == Track.NONE:
            raise ValidationError("Grades 10-12 must be Arts, Science or Commerce.")

    def __str__(self):
        return self.name


class TeacherAssignment(models.Model):
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="assignments")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="assignments")

    class Meta:
        unique_together = ("teacher", "subject", "school_class")

    def __str__(self):
        return f"{self.teacher} – {self.subject.code} – {self.school_class}"


class TimetableSlot(models.Model):
    DAYS = [(1, "Monday"), (2, "Tuesday"), (3, "Wednesday"), (4, "Thursday"), (5, "Friday")]
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="slots")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="slots")
    day = models.PositiveSmallIntegerField(choices=DAYS)
    period = models.PositiveSmallIntegerField(help_text="Period number 1, 2, 3 ...")
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    room = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["day", "period"]

    def clean(self):
        qs = TimetableSlot.objects.filter(day=self.day, period=self.period).exclude(pk=self.pk)
        if qs.filter(teacher=self.teacher).exists():
            raise ValidationError("Clash: this teacher already has a lesson in that period.")
        if qs.filter(school_class=self.school_class).exists():
            raise ValidationError("Clash: this class already has a lesson in that period.")
        if self.room and qs.filter(room=self.room).exists():
            raise ValidationError("Clash: this room is already used in that period.")

    def __str__(self):
        return f"{self.school_class} {self.get_day_display()} P{self.period} {self.subject.code}"


class ExamTimetable(models.Model):
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    venue = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["date", "start_time"]

    def __str__(self):
        return f"{self.school_class} {self.subject.code} {self.date}"


class Syllabus(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    grade = models.PositiveSmallIntegerField(choices=SchoolClass.GRADES)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to="syllabus/", blank=True, null=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "syllabi"

    def __str__(self):
        return self.title


class SchemeOfWork(models.Model):
    teacher = models.ForeignKey(User, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE)
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    week = models.PositiveSmallIntegerField()
    topic = models.CharField(max_length=255)
    covered = models.BooleanField(default=False)
    covered_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["term", "week"]
        verbose_name_plural = "schemes of work"

    def __str__(self):
        return f"{self.subject.code} {self.school_class} wk{self.week}"


class LessonNote(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Needs revision"

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="lesson_notes")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE)
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    week = models.PositiveSmallIntegerField()
    topic = models.CharField(max_length=255)
    file = models.FileField(upload_to="lesson_notes/", blank=True, null=True)
    content = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="notes_reviewed")
    review_comment = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.topic} ({self.get_status_display()})"
