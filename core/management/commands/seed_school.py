from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from academics.models import Department, SchoolClass, Subject, AcademicSession, Term, Track
from core.models import SchoolSettings

DEPARTMENTS = ["Science Department", "Language & Humanities Department", "Business & ICT Department",
               "Technical & Vocational Department", "Arts, PE & Social Sciences Department"]
SUBJECTS = [("MATH", "Mathematics", 0), ("ENG", "English Language", 1), ("PHY", "Physics", 0), ("CHEM", "Chemistry", 0),
            ("BIO", "Biology", 0), ("ICT", "ICT", 2), ("ECON", "Economics", 2), ("ACC", "Accounting", 2),
            ("GEO", "Geography", 4), ("HIST", "History", 1), ("LIT", "Literature", 1), ("PE", "Physical Education", 4)]

# group name -> list of (app_label, model) with full add/change/delete/view
GROUPS = {
    "Vice Principal": ["accounts", "academics", "assessment", "hr", "communication", "students", "cluster"],
    "Senior Teacher": ["academics", "assessment", "communication"],
    "Bursar": ["finance"],
    "Office Secretary": ["accounts", "students", "communication"],
    "I.T. Teacher / System Support": ["accounts", "core", "communication", "library_mgmt", "cluster"],
    "Librarian": ["library_mgmt"],
    "Teacher": [],
}
TEACHER_EXTRA = ["add_lessonnote", "change_lessonnote", "view_lessonnote", "view_result", "add_result", "change_result",
                 "add_schemeofwork", "change_schemeofwork", "view_schemeofwork", "view_student", "view_schoolclass",
                 "view_subject", "add_attendancerecord", "change_attendancerecord", "view_attendancerecord",
                 "add_disciplinerecord", "view_disciplinerecord", "view_timetableslot", "view_notice"]
# users need view on user model so autocomplete_fields work for staff who manage HR/finance etc.
VIEW_USER = "view_user"


class Command(BaseCommand):
    help = "Seed departments, classes 7A-9F and 10-12 Arts/Science/Commerce 1-4, subjects, session, settings and role groups (idempotent)."

    def handle(self, *a, **o):
        SchoolSettings.get()
        depts = [Department.objects.get_or_create(name=n)[0] for n in DEPARTMENTS]
        for code, name, d in SUBJECTS:
            Subject.objects.get_or_create(code=code, defaults={"name": name, "department": depts[d]})
        for g in (7, 8, 9):
            for sec in "ABCDEF":
                SchoolClass.objects.get_or_create(grade=g, track=Track.NONE, section=sec)
        for g in (10, 11, 12):
            for tr in (Track.ARTS, Track.SCIENCE, Track.COMMERCE):
                for n in "1234":
                    SchoolClass.objects.get_or_create(grade=g, track=tr, section=n)
        from students.models import PlacementRule
        if not PlacementRule.objects.exists():
            bands = [(0, 20), (21, 30), (31, 40), (41, 99)]
            for tr in (Track.ARTS, Track.SCIENCE, Track.COMMERCE):
                for n, (lo, hi) in zip("1234", bands):
                    PlacementRule.objects.create(grade=10, track=tr, min_aggregate=lo, max_aggregate=hi,
                                                 target_class=SchoolClass.objects.get(grade=10, track=tr, section=n),
                                                 note="Example band - edit before opening admissions")
        if not AcademicSession.objects.exists():
            s = AcademicSession.objects.create(name="2026/2027", is_current=True)
            for i, n in enumerate(("Term 1", "Term 2", "Term 3")):
                Term.objects.create(session=s, name=n, is_current=(i == 0))
        for gname, apps in GROUPS.items():
            g, _ = Group.objects.get_or_create(name=gname)
            perms = Permission.objects.filter(content_type__app_label__in=apps) if apps else Permission.objects.none()
            extra = Permission.objects.filter(codename__in=[VIEW_USER, "view_department", "view_term", "view_academicsession"])
            if gname == "Teacher":
                extra = extra | Permission.objects.filter(codename__in=TEACHER_EXTRA)
            g.permissions.set(list(perms) + list(extra))
        self.stdout.write(self.style.SUCCESS("School seeded."))
