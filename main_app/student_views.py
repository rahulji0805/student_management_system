from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import FeedbackForm
from .models import *


def student_home(request):
    sm = request.user.student.attendance_summary()
    return render(request, 'student/home.html', {
        'sm': sm, 'labels': [r['subject'] for r in sm['rows']],
        'pres': [r['present'] for r in sm['rows']], 'abs': [r['absent'] for r in sm['rows']]})


def student_attendance(request):
    s = request.user.student
    sid = request.GET.get('subject', '')
    sid = sid if sid.isdigit() else ''
    qs = AttendanceReport.objects.filter(student=s).select_related('attendance__subject').order_by('-attendance__date')
    if sid:
        qs = qs.filter(attendance__subject_id=sid)
    return render(request, 'student/attendance.html', {'reports': qs, 'subjects': Subject.objects.filter(course=s.course), 'sid': sid})


def student_feedback(request):
    s = request.user.student
    form = FeedbackForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        fb = form.save(commit=False)
        fb.student = s
        fb.save()
        messages.success(request, 'Feedback submitted')
        return redirect('student_feedback')
    return render(request, 'student/feedback.html', {'form': form, 'items': FeedbackStudent.objects.filter(student=s).order_by('-created_at')})
