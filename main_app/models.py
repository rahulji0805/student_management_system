from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class CustomUserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError('Email is required')
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)  # PBKDF2-SHA256 + salt
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault('is_staff', False)
        extra.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, user_type=1)
        return self._create_user(email, password, **extra)


class CustomUser(AbstractUser):
    HOD, STAFF, STUDENT = 1, 2, 3
    USER_TYPES = ((1, 'HOD'), (2, 'Staff'), (3, 'Student'))
    username = None
    email = models.EmailField(unique=True)
    user_type = models.PositiveSmallIntegerField(choices=USER_TYPES, default=1)
    gender = models.CharField(max_length=1, choices=[('M', 'Male'), ('F', 'Female'), ('O', 'Other')], default='M')
    profile_pic = models.ImageField(upload_to='profile_pics', blank=True)
    address = models.TextField(blank=True)
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
    objects = CustomUserManager()

    def __str__(self):
        return f'{self.first_name} {self.last_name}'.strip() or self.email


class Course(models.Model):
    name = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Session(models.Model):
    start_year = models.DateField()
    end_year = models.DateField()

    def __str__(self):
        return f'{self.start_year.year}-{self.end_year.year}'


class Admin(models.Model):
    admin = models.OneToOneField(CustomUser, on_delete=models.CASCADE)


class Staff(models.Model):
    admin = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return str(self.admin)


class Student(models.Model):
    admin = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True)
    session = models.ForeignKey(Session, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return str(self.admin)

    def attendance_summary(self):
        """Per-subject + overall present/absent/percentage (2 queries, no division by zero)."""
        counts = {r['attendance__subject']: r for r in AttendanceReport.objects.filter(student=self)
                  .values('attendance__subject')
                  .annotate(p=models.Count('id', filter=models.Q(status=True)),
                            a=models.Count('id', filter=models.Q(status=False)))}
        rows, tp, ta = [], 0, 0
        for sub in Subject.objects.filter(course=self.course):
            c = counts.get(sub.id, {})
            p, a = c.get('p', 0), c.get('a', 0)
            rows.append({'subject': sub.name, 'present': p, 'absent': a,
                         'percent': round(100 * p / (p + a), 1) if p + a else 0})
            tp, ta = tp + p, ta + a
        return {'rows': rows, 'present': tp, 'absent': ta, 'total': tp + ta,
                'percent': round(100 * tp / (tp + ta), 1) if tp + ta else 0}


class Subject(models.Model):
    name = models.CharField(max_length=120)
    staff = models.ForeignKey(Staff, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)

    def __str__(self):
        return f'{self.name} ({self.course})'


class Attendance(models.Model):
    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('session', 'subject', 'date')


class AttendanceReport(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    attendance = models.ForeignKey(Attendance, on_delete=models.CASCADE)
    status = models.BooleanField(default=False)  # True = present


class FeedbackStudent(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    feedback = models.TextField()
    reply = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


@receiver(post_save, sender=CustomUser)
def create_profile(sender, instance, created, **kw):
    if created:
        {1: Admin, 2: Staff, 3: Student}[instance.user_type].objects.create(admin=instance)
