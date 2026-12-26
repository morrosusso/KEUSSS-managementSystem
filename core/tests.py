from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client
from django.urls import reverse
from academics.models import SchoolClass, Subject, Term
from assessment.models import Result, ReportCard
from core.models import SchoolSettings
from students.models import Application, Student

User = get_user_model()


class PortalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_school")
        cls.admin = User.objects.create_superuser("boss", "b@x.com", "pw12345!", role="PRINCIPAL")

    def signup(self, email="amie@example.com"):
        c = Client()
        r = c.post(reverse("students:apply"), {"full_name": "Amie Jallow", "email": email, "gender": "F",
                                               "password": "secret1", "confirm_password": "secret1"})
        return c, r

    def test_seed_classes(self):
        self.assertEqual(SchoolClass.objects.count(), 54)
        self.assertTrue(SchoolClass.objects.filter(grade=10, track="ARTS", section="4").exists())

    def test_admissions_toggle(self):
        s = SchoolSettings.get()
        s.admissions_open = False; s.save()
        self.assertEqual(Client().get(reverse("students:apply")).status_code, 403)
        s.admissions_open = True; s.save()
        self.assertEqual(Client().get(reverse("students:apply")).status_code, 200)

    def _accepted(self):
        s = SchoolSettings.get(); s.admissions_open = True; s.save()
        c, r = self.signup()
        self.assertEqual(r.status_code, 302)
        app = Application.objects.get()
        app.applying_for_grade, app.applying_for_track, app.status = 10, "ARTS", "PENDING"
        app.save()
        admin = Client(); admin.force_login(self.admin)
        klass = SchoolClass.objects.get(grade=10, track="ARTS", section="1")
        data = {"user": app.user_id, "kind": "NEW", "applying_for_grade": 10, "applying_for_track": "ARTS",
                "nationality": "Gambian", "status": "ACCEPTED", "assigned_class": klass.pk,
                "documents-TOTAL_FORMS": 0, "documents-INITIAL_FORMS": 0, "documents-MIN_NUM_FORMS": 0, "documents-MAX_NUM_FORMS": 1000}
        r = admin.post(f"/admin/students/application/{app.pk}/change/", data)
        return admin, app, r

    def test_accept_creates_credentials_and_letter(self):
        admin, app, r = self._accepted()
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["adminform"].form.errors)
        self.assertEqual(r.url, reverse("students:letter_ready"))
        st = Student.objects.get()
        self.assertTrue(st.student_id.isdigit() and len(st.student_id) == 7)
        self.assertTrue(st.student_id.startswith(str(st.enrolment_year)))
        self.assertEqual(st.user.username, st.student_id)
        self.assertTrue(st.initial_password.isdigit() and len(st.initial_password) == 6)
        self.assertEqual(str(st.current_class), "10 Arts 1")
        page = admin.get(reverse("students:letter_ready"))
        self.assertEqual(page.status_code, 200)
        anon_student = Client(); anon_student.force_login(Student.objects.get().user)
        self.assertEqual(anon_student.get(reverse("students:letter_ready")).status_code, 403)
        pdf = admin.get(reverse("students:acceptance_letter"))
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        # student can log in, also with different case / spaces irrelevant digits
        c = Client()
        self.assertTrue(c.login(username=st.student_id, password=st.initial_password))
        # password change clears temp password
        c.post(reverse("accounts:password_change"), {"old_password": st.initial_password, "new_password1": "NewPass!234", "new_password2": "NewPass!234"})
        st.refresh_from_db(); self.assertEqual(st.initial_password, "")

    def test_accept_requires_class(self):
        s = SchoolSettings.get(); s.admissions_open = True; s.save()
        self.signup(); app = Application.objects.get()
        admin = Client(); admin.force_login(self.admin)
        data = {"user": app.user_id, "kind": "NEW", "applying_for_grade": 7, "applying_for_track": "NONE", "nationality": "G",
                "status": "ACCEPTED", "documents-TOTAL_FORMS": 0, "documents-INITIAL_FORMS": 0,
                "documents-MIN_NUM_FORMS": 0, "documents-MAX_NUM_FORMS": 1000}
        r = admin.post(f"/admin/students/application/{app.pk}/change/", data)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Student.objects.exists())

    def test_csv_upload_and_report_card(self):
        admin, app, _ = self._accepted()
        st = Student.objects.get()
        teacher = User.objects.create_user("t1", password="x12345!", role="TEACHER")
        from academics.models import TeacherAssignment
        TeacherAssignment.objects.create(teacher=teacher, subject=Subject.objects.get(code="MATH"), school_class=st.current_class)
        c = Client(); c.force_login(teacher)
        term = Term.current()
        csvdata = f"student_id,subject_code,ca_score,exam_score\n{st.student_id},MATH,30,45\n9999999,MATH,1,1\n{st.student_id},NOPE,1,1\n"
        r = c.post(reverse("assessment:upload"), {"term": term.pk, "csv_file": SimpleUploadedFile("r.csv", csvdata.encode())})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Result.objects.count(), 1)
        self.assertEqual(len(r.context["report"]["errors"]), 2)
        stc = Client(); stc.force_login(st.user)
        r = stc.get(reverse("assessment:report_card", args=[st.pk, term.pk]), follow=True)
        self.assertNotEqual(r.get("Content-Type"), "application/pdf")  # not published yet
        ReportCard.objects.create(student=st, term=term, is_published=True)
        r = stc.get(reverse("assessment:report_card", args=[st.pk, term.pk]))
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertEqual(c.get(reverse("assessment:transcript", args=[st.pk])).status_code, 404)  # teacher blocked
        self.assertEqual(admin.get(reverse("assessment:transcript", args=[st.pk]))["Content-Type"], "application/pdf")

    def test_last_superuser_protected(self):
        c = Client(); c.force_login(self.admin)
        r = c.post(f"/admin/accounts/user/{self.admin.pk}/delete/", {"post": "yes"})
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_password_reset_action_and_dashboards(self):
        admin, app, _ = self._accepted()
        st = Student.objects.get()
        admin.post("/admin/accounts/user/", {"action": "reset_random_password", "_selected_action": [st.user_id]})
        st.refresh_from_db(); self.assertEqual(len(st.initial_password), 6)
        for role in ["TEACHER", "BURSAR", "VICE_PRINCIPAL", "CLEANER", "PARENT", "LIBRARIAN", "CLUSTER_MONITOR"]:
            u = User.objects.create_user(f"u_{role}", password="x12345!", role=role)
            c = Client(); c.force_login(u)
            r = c.get(reverse("core:dashboard"), follow=True)
            self.assertEqual(r.status_code, 200, role)
        sc = Client(); sc.force_login(st.user)
        self.assertEqual(sc.get(reverse("core:dashboard")).status_code, 200)
        self.assertEqual(admin.get(reverse("core:reports")).status_code, 200)

    def test_staff_group_and_admin_access(self):
        b = User.objects.create_user("bur", password="x12345!", role="BURSAR")
        self.assertTrue(b.is_staff)
        c = Client(); c.force_login(b)
        self.assertEqual(c.get("/admin/finance/invoice/").status_code, 200)
        self.assertEqual(c.get("/admin/students/student/").status_code, 403)


    def test_landing_and_portal(self):
        c = Client()
        self.assertContains(c.get("/"), "School Application Portal")
        r = c.get(reverse("core:portal"))
        self.assertContains(r, "CLOSED")
        s = SchoolSettings.get(); s.admissions_open = True; s.save()
        self.assertContains(c.get(reverse("core:portal")), "Apply now")

    def test_privacy_and_staff_only(self):
        admin, app, _ = self._accepted()
        st = Student.objects.get()
        sc = Client(); sc.force_login(st.user)
        for name in ("students:attendance", "assessment:upload", "assessment:broadsheet"):
            self.assertEqual(sc.get(reverse(name)).status_code, 404, name)
        self.assertNotContains(sc.get(reverse("core:dashboard")), "Upload grades")
        self.assertNotContains(sc.get(reverse("core:dashboard")), "Student attendance")
        self.assertEqual(sc.get("/admin/").status_code, 302)
        # second student cannot see the first
        other = User.objects.create_user("2026999", password="p12345!", role="STUDENT")
        other_st = Student.objects.create(user=other, student_id="2026999", enrolment_year=2026, current_class=st.current_class)
        oc = Client(); oc.force_login(other)
        term = Term.current()
        ReportCard.objects.create(student=st, term=term, is_published=True)
        self.assertEqual(oc.get(reverse("assessment:report_card", args=[st.pk, term.pk])).status_code, 404)
        # students cannot message students
        oc.post(reverse("core:inbox"), {"to": st.student_id, "subject": "hi", "body": "x"})
        from communication.models import DirectMessage
        self.assertEqual(DirectMessage.objects.count(), 0)
        t = User.objects.create_user("tx", password="p12345!", role="TEACHER")
        oc.post(reverse("core:inbox"), {"to": "tx", "subject": "hi", "body": "x"})
        self.assertEqual(DirectMessage.objects.count(), 1)

    def test_teacher_sees_only_own_classes(self):
        from academics.models import TeacherAssignment
        t = User.objects.create_user("tt", password="p12345!", role="TEACHER")
        mine = SchoolClass.objects.get(grade=7, section="A")
        TeacherAssignment.objects.create(teacher=t, subject=Subject.objects.get(code="MATH"), school_class=mine)
        c = Client(); c.force_login(t)
        r = c.get(reverse("students:attendance"))
        self.assertEqual(list(r.context["classes"]), [mine])
        r = c.get(reverse("assessment:broadsheet"))
        self.assertEqual(list(r.context["classes"]), [mine])

    def test_media_protected(self):
        c = Client()
        self.assertEqual(c.get("/media/applications/docs/x.pdf").status_code, 404)

    def test_menu_buttons_for_principal(self):
        c = Client(); c.force_login(self.admin)
        html = c.get(reverse("core:dashboard")).content.decode()
        for label in ("Academics", "Students", "Staff", "Finance", "Library", "PTA", "Reports", "Cluster"):
            self.assertIn(f">{label}</a>", html)


    # ---- application review, placement, files, status check
    def _apply_full(self, email="kebba@example.com", grade=10, track="SCIENCE", agg=18, submit=True):
        s = SchoolSettings.get(); s.admissions_open = True; s.save()
        c = Client()
        c.post(reverse("students:apply"), {"full_name": "Kebba Sanneh", "email": email, "gender": "M",
                                           "password": "secret1", "confirm_password": "secret1"})
        data = {"kind": "NEW", "applying_for_grade": grade, "applying_for_track": track, "aggregate": "" if agg is None else agg,
                "date_of_birth": "2010-05-04", "nationality": "Gambian", "guardian_name": "Ebrima Sanneh",
                "guardian_phone": "7000000", "previous_school": "Test UBS", "home_address": "Serrekunda",
                "results_file": SimpleUploadedFile("waec.pdf", b"%PDF-1.4 test"),
                "birth_certificate": SimpleUploadedFile("bc.png", b"\x89PNG\r\n")}
        if submit:
            data["submit"] = "1"
        else:
            data["save"] = "1"
        c.post(reverse("students:applicant_dashboard"), data)
        return c, Application.objects.get(user__email=email)

    def test_placement_rules_on_submit(self):
        _, a = self._apply_full("a@x.com", 10, "SCIENCE", 18)
        self.assertEqual(str(a.assigned_class), "10 Science 1")
        _, b = self._apply_full("bb@x.com", 10, "SCIENCE", 35)
        self.assertEqual(str(b.assigned_class), "10 Science 3")
        _, c = self._apply_full("c@x.com", 10, "ARTS", 25)
        self.assertEqual(str(c.assigned_class), "10 Arts 2")
        _, d = self._apply_full("d@x.com", 8, "NONE", None)
        self.assertEqual(d.assigned_class.grade, 8)

    def test_submit_requires_results_and_aggregate(self):
        s = SchoolSettings.get(); s.admissions_open = True; s.save()
        c = Client()
        c.post(reverse("students:apply"), {"full_name": "No Docs", "email": "n@x.com", "gender": "F",
                                           "password": "secret1", "confirm_password": "secret1"})
        c.post(reverse("students:applicant_dashboard"), {"kind": "NEW", "applying_for_grade": 10, "applying_for_track": "ARTS",
               "nationality": "G", "date_of_birth": "2010-01-01", "guardian_name": "G", "guardian_phone": "1", "submit": "1"})
        self.assertEqual(Application.objects.get().status, "DRAFT")

    def test_admin_sees_all_details_and_files(self):
        c, a = self._apply_full()
        self.assertEqual(a.status, "PENDING")
        self.assertEqual(a.documents.count(), 2)
        admin = Client(); admin.force_login(self.admin)
        lst = admin.get("/admin/students/submittedapplication/")
        self.assertContains(lst, "Kebba Sanneh")
        page = admin.get(f"/admin/students/submittedapplication/{a.pk}/change/")
        html = page.content.decode()
        for needle in ("Ebrima Sanneh", "Test UBS", "Serrekunda", "waec", "bc", "kebba@example.com", "Save and review next pending"):
            self.assertIn(needle, html)

    def test_save_and_review_next(self):
        c1, a1 = self._apply_full("p1@x.com")
        c2, a2 = self._apply_full("p2@x.com")
        admin = Client(); admin.force_login(self.admin)
        data = {"kind": "NEW", "applying_for_grade": 10, "applying_for_track": "SCIENCE", "nationality": "G", "status": "PENDING",
                "assigned_class": a1.assigned_class_id, "_next_pending": "1",
                "documents-TOTAL_FORMS": 0, "documents-INITIAL_FORMS": 0, "documents-MIN_NUM_FORMS": 0, "documents-MAX_NUM_FORMS": 1000}
        r = admin.post(f"/admin/students/submittedapplication/{a1.pk}/change/", data)
        self.assertEqual(r.status_code, 302)
        self.assertIn(f"/{a2.pk}/change/", r.url)

    def test_status_check_and_student_letter(self):
        c, a = self._apply_full()
        admin = Client(); admin.force_login(self.admin)
        from students.services import accept_application
        st = accept_application(a, self.admin)
        anon = Client()
        bad = anon.post(reverse("students:check_status"), {"email": "kebba@example.com", "password": "wrong"})
        self.assertContains(bad, "not correct")
        ok = anon.post(reverse("students:check_status"), {"email": "kebba@example.com", "password": "secret1"})
        self.assertContains(ok, st.student_id)
        self.assertContains(ok, st.initial_password)
        pdf = anon.get(reverse("students:applicant_letter"))
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertEqual(Client().get(reverse("students:applicant_letter")).status_code, 404)
        sc = Client(); self.assertTrue(sc.login(username=st.student_id, password=st.initial_password))
        self.assertTrue(sc.get(reverse("students:my_letter")).content.startswith(b"%PDF"))

    def test_bad_file_type_rejected(self):
        s = SchoolSettings.get(); s.admissions_open = True; s.save()
        c = Client()
        c.post(reverse("students:apply"), {"full_name": "X Y", "email": "z@x.com", "gender": "M", "password": "secret1", "confirm_password": "secret1"})
        c.post(reverse("students:applicant_dashboard"), {"kind": "NEW", "applying_for_grade": 7, "applying_for_track": "NONE", "nationality": "G",
               "results_file": SimpleUploadedFile("evil.exe", b"MZ"), "save": "1"})
        self.assertEqual(Application.objects.get().documents.count(), 0)
