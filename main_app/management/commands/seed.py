import random
from datetime import date, timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from main_app.models import *


class Command(BaseCommand):
    help = 'Create demo data (HOD, staff, students, attendance)'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Allow seeding demo users when DEBUG is off')

    def handle(self, *a, **k):
        if not settings.DEBUG and not k.get('force'):
            raise CommandError('Refusing to create demo users with known passwords when DEBUG is off (use --force)')
        if CustomUser.objects.filter(email='hod@sms.com').exists():
            return self.stdout.write('Already seeded')
        CustomUser.objects.create_superuser('hod@sms.com', 'admin123', first_name='Head', last_name='Dept')
        c = Course.objects.create(name='CSDA')
        s = Session.objects.create(start_year=date(2024, 7, 1), end_year=date(2028, 6, 30))
        u = CustomUser.objects.create_user('staff@sms.com', 'staff123', user_type=2, first_name='Fac', last_name='Ulty')
        st = u.staff; st.course = c; st.save()
        subs = [Subject.objects.create(name=n, staff=st, course=c) for n in ('DBMS', 'Operating Systems', 'Statistics')]
        studs = []
        for i, n in enumerate(['Satwik', 'Jinay', 'Asha', 'Ravi', 'Neha'], 1):
            u = CustomUser.objects.create_user(f'student{i}@sms.com', 'student123', user_type=3, first_name=n, last_name='Demo')
            p = u.student; p.course, p.session = c, s; p.save(); studs.append(p)
        random.seed(1)
        for sub in subs:
            for d in range(10):
                a = Attendance.objects.create(session=s, subject=sub, date=date.today() - timedelta(days=d + 1))
                AttendanceReport.objects.bulk_create([AttendanceReport(student=x, attendance=a, status=random.random() < .8) for x in studs])
        self.stdout.write('Seeded. hod@sms.com/admin123  staff@sms.com/staff123  student1@sms.com/student123')
