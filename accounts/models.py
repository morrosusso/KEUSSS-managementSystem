from django.contrib.auth.models import AbstractUser, Group
from django.db import models


class Role(models.TextChoices):
    PRINCIPAL = "PRINCIPAL", "Principal"
    VICE_PRINCIPAL = "VICE_PRINCIPAL", "Vice Principal"
    SENIOR_TEACHER = "SENIOR_TEACHER", "Senior Teacher"
    BURSAR = "BURSAR", "Bursar"
    SECRETARY = "SECRETARY", "Office Secretary"
    IT_SUPPORT = "IT_SUPPORT", "I.T. Teacher / System Support"
    LIBRARIAN = "LIBRARIAN", "Librarian"
    TEACHER = "TEACHER", "Teacher"
    CLEANER = "CLEANER", "Cleaner"
    CARETAKER = "CARETAKER", "Caretaker"
    WATCHMAN = "WATCHMAN", "Watchman"
    PARENT = "PARENT", "Parent / PTA"
    STUDENT = "STUDENT", "Student"
    APPLICANT = "APPLICANT", "Applicant"
    CLUSTER_MONITOR = "CLUSTER_MONITOR", "Cluster Monitor (MoBSE)"


ADMIN_PERMISSION_ROLES = {
    Role.PRINCIPAL, Role.VICE_PRINCIPAL, Role.SENIOR_TEACHER,
    Role.SECRETARY, Role.IT_SUPPORT, Role.BURSAR,
}
NON_TEACHING_ROLES = {Role.CLEANER, Role.CARETAKER, Role.WATCHMAN, Role.LIBRARIAN, Role.SECRETARY, Role.IT_SUPPORT}
# Roles that can log into /admin/ (what they can do there is set by their group).
ADMIN_SITE_ROLES = {
    Role.PRINCIPAL, Role.VICE_PRINCIPAL, Role.SENIOR_TEACHER, Role.BURSAR, Role.SECRETARY,
    Role.IT_SUPPORT, Role.LIBRARIAN, Role.TEACHER,
}


class User(AbstractUser):
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.TEACHER)
    phone = models.CharField(max_length=30, blank=True)
    gender = models.CharField(max_length=1, choices=[("M", "Male"), ("F", "Female")], blank=True)
    photo = models.ImageField(upload_to="photos/", blank=True, null=True)

    class Meta:
        ordering = ["username"]

    @property
    def is_admin_permission(self):
        return self.is_superuser or self.role in ADMIN_PERMISSION_ROLES

    @property
    def is_school_staff(self):
        return self.is_superuser or self.role not in {Role.STUDENT, Role.PARENT, Role.APPLICANT, Role.CLUSTER_MONITOR}

    def teaches_class(self, school_class):
        """Admin-permission staff: any class. Others: classes they lead or are assigned to."""
        if self.is_admin_permission:
            return True
        if not self.is_teaching or school_class is None:
            return False
        return school_class.class_teacher_id == self.pk or self.assignments.filter(school_class=school_class).exists()

    @property
    def is_teaching(self):
        return self.role in {Role.TEACHER, Role.SENIOR_TEACHER, Role.VICE_PRINCIPAL, Role.PRINCIPAL}

    @property
    def is_non_teaching(self):
        return self.role in NON_TEACHING_ROLES or self.role in {Role.CLEANER, Role.CARETAKER, Role.WATCHMAN}

    def save(self, *args, **kwargs):
        if self.role == Role.PRINCIPAL:
            self.is_superuser = True
        if self.role in ADMIN_SITE_ROLES:
            self.is_staff = True
        elif not self.is_superuser:
            self.is_staff = False
        super().save(*args, **kwargs)
        # Give the matching permission group (created by `seed_school`).
        if self.role in ADMIN_SITE_ROLES and not self.is_superuser:
            g = Group.objects.filter(name=self.get_role_display()).first()
            if g and not self.groups.filter(pk=g.pk).exists():
                self.groups.add(g)

    def __str__(self):
        return self.get_full_name() or self.username
