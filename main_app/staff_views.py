import json
from datetime import date as _date

from django.db import transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from .models import *


def staff_home(request):
    subs = Subject.objects.filter(staff=request.user.staff).select_related('course')
    return render(request, 'staff/home.html', {'subjects': subs, 'n_att': Attendance.objects.filter(subject__in=subs).count()})


def _ctx(request):
    return {'subjects': Subject.objects.filter(staff=request.user.staff).select_related('course'),
            'sessions': Session.objects.all(), 'today': _date.today().isoformat()}


def take_attendance(request):
    return render(request, 'staff/take.html', _ctx(request))


def update_attendance_page(request):
    return render(request, 'staff/update.html', _ctx(request))


def _bad(msg, status=400):
    return JsonResponse({'ok': False, 'error': msg}, status=status)


def _json_body(request):
    try:
        d = json.loads(request.body)
        return d if isinstance(d, dict) else None
    except (ValueError, TypeError):
        return None


def _own_subject(request, sid):
    try:
        sub = Subject.objects.select_related('course').get(pk=int(sid))
    except (TypeError, ValueError, Subject.DoesNotExist):
        return None
    return sub if sub.staff_id == request.user.staff.id else None


def _roster(sub, session_id):
    return Student.objects.filter(course=sub.course, session_id=session_id).select_related('admin')


def _norm_students(d):
    """Return {student_id: bool} from the payload, or None if malformed."""
    try:
        return {int(s['id']): bool(s['status']) for s in d['students']}
    except (KeyError, TypeError, ValueError):
        return None


@require_POST
def get_students(request):
    sub = _own_subject(request, request.POST.get('subject'))
    if not sub:
        return HttpResponseForbidden()
    qs = _roster(sub, request.POST.get('session') or 0)
    return JsonResponse([{'id': s.id, 'name': str(s.admin)} for s in qs], safe=False)


@require_POST
def save_attendance(request):
    d = _json_body(request)
    if d is None:
        return _bad('Invalid request')
    sub = _own_subject(request, d.get('subject'))
    if not sub:
        return HttpResponseForbidden()
    try:
        session = Session.objects.get(pk=int(d.get('session')))
        day = _date.fromisoformat(d.get('date'))
    except (TypeError, ValueError, Session.DoesNotExist):
        return _bad('Invalid session or date')
    if day > _date.today():
        return _bad('Cannot mark attendance for a future date')
    marks = _norm_students(d)
    if not marks:
        return _bad('No students submitted')
    allowed = set(_roster(sub, session.id).values_list('id', flat=True))
    if not set(marks) <= allowed:
        return _bad('Some students do not belong to this subject/session')
    with transaction.atomic():  # all-or-nothing: no orphan Attendance rows
        att, created = Attendance.objects.get_or_create(subject=sub, session=session, date=day)
        if not created:
            return _bad('Attendance already taken for this date; use Update.', 409)
        AttendanceReport.objects.bulk_create(
            [AttendanceReport(student_id=sid, attendance=att, status=st) for sid, st in marks.items()])
    return JsonResponse({'ok': True})


@require_POST
def get_attendance_dates(request):
    sub = _own_subject(request, request.POST.get('subject'))
    if not sub:
        return HttpResponseForbidden()
    qs = Attendance.objects.filter(subject=sub, session_id=request.POST.get('session') or 0).order_by('-date')
    return JsonResponse([{'id': a.id, 'date': a.date.isoformat()} for a in qs], safe=False)


def _own_attendance(request, aid):
    try:
        att = Attendance.objects.select_related('subject').get(pk=int(aid))
    except (TypeError, ValueError, Attendance.DoesNotExist):
        return None
    return att if att.subject.staff_id == request.user.staff.id else None


@require_POST
def get_student_attendance(request):
    att = _own_attendance(request, request.POST.get('attendance'))
    if not att:
        return HttpResponseForbidden()
    rs = att.attendancereport_set.select_related('student__admin')
    return JsonResponse([{'id': r.student_id, 'name': str(r.student.admin), 'status': r.status} for r in rs], safe=False)


@require_POST
def update_attendance(request):
    d = _json_body(request)
    if d is None:
        return _bad('Invalid request')
    att = _own_attendance(request, d.get('attendance'))
    if not att:
        return HttpResponseForbidden()
    marks = _norm_students(d)
    if marks is None:
        return _bad('Invalid students list')
    with transaction.atomic():
        for sid, st in marks.items():
            AttendanceReport.objects.filter(attendance=att, student_id=sid).update(status=st)
    return JsonResponse({'ok': True})
