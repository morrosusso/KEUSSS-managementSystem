import secrets
from django.conf import settings
from django.db import models
from django.utils import timezone
from academics.models import SchoolClass, Track

User = settings.AUTH_USER_MODEL

GENDER = [("M", "Male"), ("F", "Female")]


class Application(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft (not submitted)"
        PENDING = "PENDING", "Pending review"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"

    class Kind(models.TextChoices):
        NEW = "NEW", "New admission"
        TRANSFER = "TRANSFER", "Transfer"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="application")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.NEW)
    applying_for_grade = models.PositiveSmallIntegerField(choices=SchoolClass.GRADES, default=7)
    applying_for_track = models.CharField(max_length=10, choices=Track.choices, default=Track.NONE,
                                          help_text="Grades 10-12 only")
    # biodata
    date_of_birth = models.DateField(null=True, blank=True)
    place_of_birth = models.CharField(max_length=120, blank=True)
    nationality = models.CharField(max_length=60, default="Gambian")
    religion = models.CharField(max_length=40, blank=True)
    home_address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    previous_school = models.CharField(max_length=200, blank=True)
    previous_grade = models.CharField(max_length=30, blank=True)
    aggregate = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Previous exam aggregate, if known")
    special_needs = models.CharField(max_length=255, blank=True, help_text="Special needs, if any")
    # guardian
    guardian_name = models.CharField(max_length=150, blank=True)
    guardian_relationship = models.CharField(max_length=60, blank=True)
    guardian_phone = models.CharField(max_length=30, blank=True)
    guardian_email = models.EmailField(blank=True)
    guardian_address = models.CharField(max_length=255, blank=True)
    guardian_occupation = models.CharField(max_length=100, blank=True)
    passport_photo = models.ImageField(upload_to="applications/photos/", blank=True, null=True)
    # decision
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    assigned_class = models.ForeignKey(SchoolClass, null=True, blank=True, on_delete=models.SET_NULL,
                                       help_text="Pick the class to place the student in, then set status to Accepted.")
    placement_auto = models.BooleanField(default=True, help_text="True while the class was chosen by the placement rules; becomes False when staff change it")
    applicant_password_hash = models.CharField(max_length=128, blank=True, editable=False)
    review_remarks = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "application"
        verbose_name_plural = "2. All applications (incl. drafts)"

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username

    def __str__(self):
        return f"{self.full_name} – Grade {self.applying_for_grade} ({self.get_status_display()})"


class ApplicantDocument(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="documents")
    label = models.CharField(max_length=120, help_text="e.g. Birth certificate, Grade 9 results")
    file = models.FileField(upload_to="applications/docs/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.label


class Student(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        GRADUATED = "GRADUATED", "Graduated"
        TRANSFERRED = "TRANSFERRED", "Transferred out"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student_profile")
    student_id = models.CharField(max_length=12, unique=True, help_text="Also the login username")
    enrolment_year = models.PositiveSmallIntegerField()
    application = models.OneToOneField(Application, null=True, blank=True, on_delete=models.SET_NULL, related_name="student")
    current_class = models.ForeignKey(SchoolClass, null=True, blank=True, on_delete=models.SET_NULL, related_name="students")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    gender = models.CharField(max_length=1, choices=GENDER, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    nationality = models.CharField(max_length=60, blank=True)
    previous_school = models.CharField(max_length=200, blank=True)
    guardian_name = models.CharField(max_length=150, blank=True)
    guardian_phone = models.CharField(max_length=30, blank=True)
    is_sen = models.BooleanField("Special needs (SEN)", default=False)
    sen_notes = models.CharField(max_length=255, blank=True)
    initial_password = models.CharField(max_length=12, blank=True, editable=False,
                                        help_text="Temporary password; cleared when the student changes it.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["student_id"]

    @property
    def full_name(self):
        return self.user.get_full_name() or self.student_id

    def __str__(self):
        return f"{self.student_id} – {self.full_name}"


class ParentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="parent_profile")
    children = models.ManyToManyField(Student, blank=True, related_name="parents")
    occupation = models.CharField(max_length=100, blank=True)
    address = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"Parent: {self.user}"


class DisciplineRecord(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="discipline")
    date = models.DateField(default=timezone.localdate)
    category = models.CharField(max_length=80, help_text="e.g. Lateness, Fighting, Commendation")
    description = models.TextField()
    action_taken = models.CharField(max_length=255, blank=True)
    flagged = models.BooleanField(default=False, help_text="Show on Principal's dashboard")
    reported_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.student} – {self.category}"


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "P", "Present"
        ABSENT = "A", "Absent"
        LATE = "L", "Late"
        EXCUSED = "E", "Excused"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=1, choices=Status.choices, default=Status.PRESENT)
    remarks = models.CharField(max_length=120, blank=True)
    marked_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-date"]
        unique_together = ("student", "date")

    def __str__(self):
        return f"{self.student.student_id} {self.date} {self.status}"


class SubmittedApplication(Application):
    """Shortcut in the admin menu: applications waiting for review."""
    class Meta:
        proxy = True
        verbose_name = "application submitted (to review)"
        verbose_name_plural = "1. Applications submitted (to review)"


class PlacementRule(models.Model):
    """Set these BEFORE opening admissions. e.g. Science, aggregate 6-20 -> Science 1."""
    grade = models.PositiveSmallIntegerField(choices=SchoolClass.GRADES, default=10)
    track = models.CharField(max_length=10, choices=Track.choices, default=Track.SCIENCE)
    min_aggregate = models.PositiveSmallIntegerField(default=0, help_text="Lowest aggregate this rule covers (e.g. 6)")
    max_aggregate = models.PositiveSmallIntegerField(default=20, help_text="Highest aggregate this rule covers (e.g. 20)")
    target_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="placement_rules")
    is_active = models.BooleanField(default=True)
    note = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["grade", "track", "min_aggregate"]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.min_aggregate > self.max_aggregate:
            raise ValidationError("Minimum aggregate cannot be higher than the maximum.")
        c = self.target_class_id and self.target_class
        if c and (c.grade != self.grade or c.track != self.track):
            raise ValidationError("The class must be in the same grade and track as the rule.")

    def __str__(self):
        return f"Grade {self.grade} {self.get_track_display()}: aggregate {self.min_aggregate}-{self.max_aggregate} -> {self.target_class}"
