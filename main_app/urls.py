from django.urls import path
from . import views, hod_views as h, staff_views as s, student_views as st

urlpatterns = [
    path('', views.login_page, name='login_page'),
    path('doLogin/', views.do_login, name='do_login'),
    path('logout/', views.logout_user, name='logout_user'),
    path('profile/', views.profile, name='profile'),
    path('healthz/', views.healthz, name='healthz'),
    # HOD
    path('hod/', h.admin_home, name='admin_home'),
    path('hod/<str:kind>/', h.manage, name='manage'),
    path('hod/<str:kind>/add/', h.edit, name='add'),
    path('hod/<str:kind>/<int:pk>/edit/', h.edit, name='edit'),
    path('hod/<str:kind>/<int:pk>/delete/', h.delete, name='delete'),
    path('hod-feedback/', h.student_feedback, name='admin_feedback'),
    path('hod-feedback/reply/', h.student_feedback_message, name='student_feedback_message'),
    path('hod-attendance/', h.view_attendance, name='admin_attendance'),
    path('hod-attendance/export/', h.export_attendance_csv, name='export_attendance'),
    # Staff
    path('staff/', s.staff_home, name='staff_home'),
    path('staff/take/', s.take_attendance, name='take_attendance'),
    path('staff/update/', s.update_attendance_page, name='update_attendance_page'),
    path('staff/api/students/', s.get_students, name='get_students'),
    path('staff/api/save/', s.save_attendance, name='save_attendance'),
    path('staff/api/dates/', s.get_attendance_dates, name='get_attendance_dates'),
    path('staff/api/records/', s.get_student_attendance, name='get_student_attendance'),
    path('staff/api/update/', s.update_attendance, name='update_attendance'),
    # Student
    path('student/', st.student_home, name='student_home'),
    path('student/attendance/', st.student_attendance, name='student_attendance'),
    path('student/feedback/', st.student_feedback, name='student_feedback'),
]
