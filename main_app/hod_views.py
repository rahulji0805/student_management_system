import csv
import json
from datetime import date as _date

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CourseForm, SessionForm, SubjectForm, StaffForm, StudentForm
from .models import *


LOW_ATTENDANCE = 75


def admin_home(request):
    subs = Subject.objects.annotate(n=Count('attendance'))
    low = (AttendanceReport.objects.values('student', 'student__admin__first_name', 'student__admin__last_name',
                                            'student__admin__email')
           .annotate(total=Count('id'), present=Count('id', filter=Q(status=True))))
    defaulters = sorted(
        ({'name': f"{r['student__admin__first_name']} {r['student__admin__last_name']}".strip() or r['student__admin__email'],
          'pct': round(100 * r['present'] / r['total'], 1), 'present': r['present'], 'total': r['total']}
         for r in low if r['total'] and 100 * r['present'] / r['total'] < LOW_ATTENDANCE),
        key=lambda x: x['pct'])
    ctx = {'students': Student.objects.count(), 'staff': Staff.objects.count(),
           'courses': Course.objects.count(), 'subjects': Subject.objects.count(),
           'labels': [x.name for x in subs], 'counts': [x.n for x in subs],
           'defaulters': defaulters, 'threshold': LOW_ATTENDANCE}
    return render(request, 'hod/home.html', ctx)


# ---- generic CRUD registry -------------------------------------------------
KINDS = {
    'course': (Course, CourseForm, ['ID', 'Name'], lambda o: [o.id, o.name]),
    'session': (Session, SessionForm, ['ID', 'Start', 'End'], lambda o: [o.id, o.start_year, o.end_year]),
    'subject': (Subject, SubjectForm, ['ID', 'Subject', 'Course', 'Staff'], lambda o: [o.id, o.name, o.course, o.staff]),
    'staff': (Staff, StaffForm, ['ID', 'Name', 'Email', 'Course'], lambda o: [o.id, o.admin, o.admin.email, o.course]),
    'student': (Student, StudentForm, ['ID', 'Name', 'Email', 'Course', 'Session'],
                lambda o: [o.id, o.admin, o.admin.email, o.course, o.session]),
}


@transaction.atomic
def _save_user(form, kind, instance=None):
    d = form.cleaned_data
    user = instance.admin if instance else CustomUser.objects.create_user(
        d['email'], d['password'], user_type=2 if kind == 'staff' else 3)
    user.email, user.first_name, user.last_name = d['email'], d['first_name'], d['last_name']
    user.gender, user.address = d['gender'], d['address']
    if instance and d['password']:
        user.set_password(d['password'])
    if d['profile_pic']:
        user.profile_pic = d['profile_pic']
    user.save()
    prof = user.staff if kind == 'staff' else user.student
    prof.course = d['course']
    if kind == 'student':
        prof.session = d['session']
    prof.save()


def _initial(obj, kind):
    if obj is None or kind not in ('staff', 'student'):
        return None
    u = obj.admin
    d = dict(first_name=u.first_name, last_name=u.last_name, email=u.email, gender=u.gender,
             address=u.address, course=obj.course)
    if kind == 'student':
        d['session'] = obj.session
    return d


def manage(request, kind):
    if kind not in KINDS: raise Http404
    model, _, heads, row = KINDS[kind]
    rows = [(o.pk, row(o)) for o in model.objects.all()]
    return render(request, 'hod/list.html', {'kind': kind, 'heads': heads, 'rows': rows})


def edit(request, kind, pk=None):
    if kind not in KINDS: raise Http404
    model, Form, *_ = KINDS[kind]
    obj = get_object_or_404(model, pk=pk) if pk else None
    special = kind in ('staff', 'student')
    if request.method == 'POST':
        form = Form(request.POST, request.FILES, instance=obj) if special else Form(request.POST, instance=obj)
        if form.is_valid():
            _save_user(form, kind, obj) if special else form.save()
            messages.success(request, f'{kind.title()} saved')
            return redirect('manage', kind=kind)
    else:
        form = Form(initial=_initial(obj, kind), instance=obj) if special else Form(instance=obj)
    return render(request, 'hod/form.html', {'form': form, 'kind': kind, 'editing': bool(obj)})


@require_POST
def delete(request, kind, pk):
    if kind not in KINDS: raise Http404
    model = KINDS[kind][0]
    obj = get_object_or_404(model, pk=pk)
    (obj.admin if kind in ('staff', 'student') else obj).delete()
    messages.success(request, f'{kind.title()} deleted')
    return redirect('manage', kind=kind)


# ---- feedback --------------------------------------------------------------
def student_feedback(request):
    return render(request, 'hod/feedback.html', {'items': FeedbackStudent.objects.select_related('student__admin').order_by('-created_at')})


@require_POST
def student_feedback_message(request):
    try:
        d = json.loads(request.body)
        fb = get_object_or_404(FeedbackStudent, pk=int(d['id']))
        fb.reply = str(d['reply']).strip()[:2000]
    except (ValueError, TypeError, KeyError):
        return JsonResponse({'ok': False, 'error': 'Invalid request'}, status=400)
    fb.save()
    return JsonResponse({'ok': True})


# ---- attendance audit ------------------------------------------------------
def _filtered_attendance(request):
    sid, date = request.GET.get('subject', ''), request.GET.get('date', '')
    sid = sid if sid.isdigit() else ''
    try:
        date = _date.fromisoformat(date).isoformat() if date else ''
    except ValueError:
        date = ''
    recs = Attendance.objects.select_related('subject', 'session').order_by('-date', '-id')
    if sid:
        recs = recs.filter(subject_id=sid)
    if date:
        recs = recs.filter(date=date)
    return recs, sid, date


def view_attendance(request):
    recs, sid, date = _filtered_attendance(request)
    recs = recs.prefetch_related('attendancereport_set__student__admin')[:100]  # latest 100; use CSV for all
    out = []
    for a in recs:
        r = list(a.attendancereport_set.all())
        out.append({'att': a, 'present': [x.student for x in r if x.status], 'absent': [x.student for x in r if not x.status]})
    return render(request, 'hod/attendance.html', {'subjects': Subject.objects.all(), 'records': out, 'sid': sid, 'date': date})


def export_attendance_csv(request):
    recs, _, _ = _filtered_attendance(request)
    resp = HttpResponse(content_type='text/csv')
    resp['Content-Disposition'] = 'attachment; filename="attendance.csv"'
    w = csv.writer(resp)
    w.writerow(['Date', 'Subject', 'Session', 'Student', 'Email', 'Status'])
    rows = AttendanceReport.objects.filter(attendance__in=recs).select_related(
        'attendance__subject', 'attendance__session', 'student__admin').order_by('-attendance__date')
    for r in rows.iterator():
        # prefix risky cells so spreadsheets don't execute them as formulas
        name = str(r.student.admin)
        name = "'" + name if name.startswith(('=', '+', '-', '@')) else name
        w.writerow([r.attendance.date, r.attendance.subject.name, r.attendance.session, name,
                    r.student.admin.email, 'Present' if r.status else 'Absent'])
    return resp
