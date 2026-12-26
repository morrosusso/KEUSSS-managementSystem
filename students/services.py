import secrets
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model
from .models import Student, Application

User = get_user_model()


def random_password(n=6):
    return "".join(secrets.choice("0123456789") for _ in range(n))


def generate_student_id(year=None):
    """Enrolment year + 3 random digits (4 if the year's 3-digit pool is used up). Digits only, unique."""
    year = year or timezone.localdate().year
    for width in (3, 4, 5):
        used = set(User.objects.filter(username__startswith=str(year)).values_list("username", flat=True))
        for _ in range(200):
            cand = f"{year}{secrets.randbelow(10 ** width):0{width}d}"
            if cand not in used and not Student.objects.filter(student_id=cand).exists():
                return cand
    raise RuntimeError("Could not generate a unique student ID")


@transaction.atomic
def accept_application(app, accepted_by=None):
    """Create/convert the student account. Returns the Student. Safe to call once per application."""
    if hasattr(app, "student") and Student.objects.filter(application=app).exists():
        return Student.objects.get(application=app)
    sid = generate_student_id()
    pw = random_password(6)
    user = app.user
    user.username = sid
    user.role = "STUDENT"
    user.is_staff = False
    user.set_password(pw)
    if not user.phone:
        user.phone = app.phone
    user.save()
    student = Student.objects.create(
        user=user, student_id=sid, enrolment_year=timezone.localdate().year, application=app,
        current_class=app.assigned_class, gender=user.gender, date_of_birth=app.date_of_birth,
        address=app.home_address, nationality=app.nationality, previous_school=app.previous_school,
        guardian_name=app.guardian_name, guardian_phone=app.guardian_phone,
        is_sen=bool(app.special_needs), sen_notes=app.special_needs, initial_password=pw,
    )
    if app.passport_photo and not user.photo:
        user.photo = app.passport_photo
        user.save(update_fields=["photo"])
    app.status = Application.Status.ACCEPTED
    app.reviewed_by = accepted_by
    app.save(update_fields=["status", "reviewed_by"])
    return student
