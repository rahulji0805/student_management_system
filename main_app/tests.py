import json
from datetime import date
from django.test import TestCase
from django.urls import reverse
from .models import *


class SMSTests(TestCase):
    def setUp(self):
        CustomUser.objects.create_superuser('hod@t.com', 'pw', first_name='H')
        self.course = Course.objects.create(name='CSDA')
        self.sess = Session.objects.create(start_year=date(2024, 7, 1), end_year=date(2028, 6, 1))
        su = CustomUser.objects.create_user('st@t.com', 'pw', user_type=2); self.staff = su.staff
        self.staff.course = self.course; self.staff.save()
        self.sub = Subject.objects.create(name='DBMS', staff=self.staff, course=self.course)
        self.studs = []
        for i in range(5):
            u = CustomUser.objects.create_user(f's{i}@t.com', 'pw', user_type=3)
            p = u.student; p.course, p.session = self.course, self.sess; p.save(); self.studs.append(p)

    def login(self, e):
        self.client.logout(); self.assertTrue(self.client.login(email=e, password='pw'))

    def test_email_login_and_signal_profiles(self):
        self.assertTrue(Admin.objects.exists() and Staff.objects.exists() and Student.objects.count() == 5)
        r = self.client.post(reverse('do_login'), {'email': 'hod@t.com', 'password': 'pw'})
        self.assertRedirects(r, reverse('admin_home'))

    def test_password_hashed(self):
        self.assertTrue(CustomUser.objects.get(email='hod@t.com').password.startswith('pbkdf2_sha256$'))

    def test_role_isolation(self):
        self.login('s0@t.com')
        self.assertRedirects(self.client.get(reverse('admin_home')), reverse('student_home'))
        self.assertRedirects(self.client.get(reverse('take_attendance')), reverse('student_home'))
        self.login('st@t.com')
        self.assertRedirects(self.client.get(reverse('manage', args=['student'])), reverse('staff_home'))
        self.client.logout()
        self.assertRedirects(self.client.get(reverse('student_home')), reverse('login_page'))

    def test_attendance_flow_and_percentage(self):
        self.login('st@t.com')
        r = self.client.post(reverse('get_students'), {'subject': self.sub.id, 'session': self.sess.id})
        self.assertEqual(len(r.json()), 5)
        for d in range(20):  # 20 sessions, student0 present in first 15
            payload = {'subject': self.sub.id, 'session': self.sess.id, 'date': f'2026-01-{d+1:02d}',
                       'students': [{'id': s.id, 'status': (s != self.studs[0] or d < 15)} for s in self.studs]}
            self.assertTrue(self.client.post(reverse('save_attendance'), json.dumps(payload), content_type='application/json').json()['ok'])
        self.assertEqual(self.studs[0].attendance_summary()['percent'], 75.0)
        self.assertEqual(self.studs[1].attendance_summary()['percent'], 100.0)
        # duplicate date rejected
        self.assertEqual(self.client.post(reverse('save_attendance'), json.dumps(payload), content_type='application/json').status_code, 409)
        # retrospective update
        att = Attendance.objects.first()
        up = {'attendance': att.id, 'students': [{'id': s.id, 'status': False} for s in self.studs]}
        self.client.post(reverse('update_attendance'), json.dumps(up), content_type='application/json')
        self.assertFalse(AttendanceReport.objects.filter(attendance=att, status=True).exists())

    def test_zero_lectures_no_div_error(self):
        self.assertEqual(self.studs[0].attendance_summary()['percent'], 0)

    def test_staff_cannot_touch_other_subject(self):
        other = CustomUser.objects.create_user('o@t.com', 'pw', user_type=2).staff
        sub2 = Subject.objects.create(name='X', staff=other, course=self.course)
        self.login('st@t.com')
        r = self.client.post(reverse('get_students'), {'subject': sub2.id, 'session': self.sess.id})
        self.assertEqual(r.status_code, 403)

    def test_feedback_loop(self):
        self.login('s0@t.com')
        self.client.post(reverse('student_feedback'), {'feedback': 'Need notes'})
        fb = FeedbackStudent.objects.get()
        self.login('hod@t.com')
        self.client.post(reverse('student_feedback_message'), json.dumps({'id': fb.id, 'reply': 'Uploaded'}), content_type='application/json')
        self.login('s0@t.com')
        self.assertContains(self.client.get(reverse('student_feedback')), 'Uploaded')

    def test_hod_crud_pages(self):
        self.login('hod@t.com')
        for k in ('course', 'session', 'subject', 'staff', 'student'):
            self.assertEqual(self.client.get(reverse('manage', args=[k])).status_code, 200)
            self.assertEqual(self.client.get(reverse('add', args=[k])).status_code, 200)
        weak = self.client.post(reverse('add', args=['student']), {'first_name': 'A', 'last_name': 'B', 'email': 'weak@t.com', 'password': 'pw12345', 'gender': 'M', 'address': 'x', 'course': self.course.id, 'session': self.sess.id})
        self.assertEqual(weak.status_code, 200)  # rejected by password validators
        self.assertFalse(CustomUser.objects.filter(email='weak@t.com').exists())
        r = self.client.post(reverse('add', args=['student']), {'first_name': 'A', 'last_name': 'B', 'email': 'new@t.com', 'password': 'Str0ng!pass99', 'gender': 'M', 'address': 'x', 'course': self.course.id, 'session': self.sess.id})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Student.objects.filter(admin__email='new@t.com', course=self.course).exists())
        self.assertEqual(self.client.get(reverse('admin_home')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin_attendance')).status_code, 200)


class HardeningTests(TestCase):
    def setUp(self):
        CustomUser.objects.create_superuser('hod@t.com', 'pw', first_name='H')
        self.course = Course.objects.create(name='CSDA')
        self.sess = Session.objects.create(start_year=date(2024, 7, 1), end_year=date(2028, 6, 1))
        self.staff = CustomUser.objects.create_user('st@t.com', 'pw', user_type=2).staff
        self.sub = Subject.objects.create(name='DBMS', staff=self.staff, course=self.course)
        self.studs = []
        for i in range(3):
            p = CustomUser.objects.create_user(f's{i}@t.com', 'pw', user_type=3, first_name=f'S{i}').student
            p.course, p.session = self.course, self.sess; p.save(); self.studs.append(p)

    def login(self, e, pw='pw'):
        self.client.logout(); self.assertTrue(self.client.login(email=e, password=pw))

    def save(self, students, day='2026-01-05', sub=None):
        return self.client.post(reverse('save_attendance'), json.dumps({
            'subject': (sub or self.sub).id, 'session': self.sess.id, 'date': day, 'students': students}),
            content_type='application/json')

    def test_xss_payload_is_escaped_not_executed(self):
        self.sub.name = '</script><script>alert(1)</script>'; self.sub.save()
        self.login('s0@t.com')
        html = self.client.get(reverse('student_home')).content.decode()
        self.assertNotIn('</script><script>alert(1)', html)
        self.assertIn('\\u003C/script\\u003E', html)  # json_script escaping

    def test_bad_student_id_is_rejected_without_orphan_attendance(self):
        self.login('st@t.com')
        r = self.save([{'id': 99999, 'status': True}])
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Attendance.objects.count(), 0)

    def test_student_outside_course_rejected(self):
        outsider = CustomUser.objects.create_user('o@t.com', 'pw', user_type=3).student  # no course/session
        self.login('st@t.com')
        self.assertEqual(self.save([{'id': outsider.id, 'status': True}]).status_code, 400)
        self.assertFalse(AttendanceReport.objects.filter(student=outsider).exists())

    def test_future_date_and_malformed_payload(self):
        self.login('st@t.com')
        self.assertEqual(self.save([{'id': self.studs[0].id, 'status': True}], day='2999-01-01').status_code, 400)
        self.assertEqual(self.client.post(reverse('save_attendance'), 'not json', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post(reverse('update_attendance'), json.dumps({'attendance': 'x', 'students': []}), content_type='application/json').status_code, 403)

    def test_login_throttle(self):
        for _ in range(5):
            self.client.post(reverse('do_login'), {'email': 'st@t.com', 'password': 'wrong'})
        r = self.client.post(reverse('do_login'), {'email': 'st@t.com', 'password': 'pw'}, follow=True)
        self.assertContains(r, 'Too many failed attempts')
        from django.core.cache import cache; cache.clear()

    def test_logout_requires_post(self):
        self.login('s0@t.com')
        self.assertEqual(self.client.get(reverse('logout_user')).status_code, 405)
        self.client.post(reverse('logout_user'))
        self.assertRedirects(self.client.get(reverse('student_home')), reverse('login_page'))

    def test_profile_update_and_password_change(self):
        self.login('s0@t.com')
        base = {'first_name': 'New', 'last_name': 'Name', 'gender': 'F', 'address': 'Murthal'}
        self.assertEqual(self.client.post(reverse('profile'), {**base, 'current_password': 'bad', 'new_password': 'Str0ng!pass99'}).status_code, 200)
        r = self.client.post(reverse('profile'), {**base, 'current_password': 'pw', 'new_password': 'Str0ng!pass99'})
        self.assertRedirects(r, reverse('profile'))
        u = CustomUser.objects.get(email='s0@t.com')
        self.assertEqual((u.first_name, u.gender), ('New', 'F'))
        self.assertTrue(u.check_password('Str0ng!pass99'))
        self.assertEqual(self.client.get(reverse('student_home')).status_code, 200)  # still logged in

    def test_profile_rejects_non_image_upload(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.login('s0@t.com')
        r = self.client.post(reverse('profile'), {'first_name': 'A', 'gender': 'M', 'profile_pic': SimpleUploadedFile('a.png', b'not an image')})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(CustomUser.objects.get(email='s0@t.com').profile_pic.name, '')

    def test_profile_requires_login(self):
        self.assertRedirects(self.client.get(reverse('profile')), reverse('login_page'))

    def test_healthz_public(self):
        r = self.client.get(reverse('healthz'))
        self.assertEqual((r.status_code, r.content), (200, b'ok'))

    def test_defaulters_and_csv_export(self):
        self.login('st@t.com')
        for d in range(4):  # student0 present once (25%), others always
            self.save([{'id': s.id, 'status': (s != self.studs[0] or d == 0)} for s in self.studs], day=f'2026-02-0{d+1}')
        self.login('hod@t.com')
        self.assertContains(self.client.get(reverse('admin_home')), 'S0')
        r = self.client.get(reverse('export_attendance'))
        self.assertEqual(r['Content-Type'], 'text/csv')
        self.assertEqual(len(r.content.decode().strip().splitlines()), 1 + 4 * 3)
        self.assertEqual(self.client.get(reverse('admin_attendance') + '?date=garbage&subject=abc').status_code, 200)

    def test_student_attendance_bad_filter(self):
        self.login('s0@t.com')
        self.assertEqual(self.client.get(reverse('student_attendance') + '?subject=abc').status_code, 200)

    def test_seed_refuses_without_debug(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        with self.settings(DEBUG=False), self.assertRaises(CommandError):
            call_command('seed')
