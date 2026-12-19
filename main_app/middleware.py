from django.shortcuts import redirect
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin

HOME = {1: 'admin_home', 2: 'staff_home', 3: 'student_home'}
ALLOWED = {1: 'hod_views', 2: 'staff_views', 3: 'student_views'}
PUBLIC = ('login_page', 'do_login', 'healthz')


class LoginCheckMiddleWare(MiddlewareMixin):
    """RBAC: each role may only reach its own views module (+ shared views.py)."""
    def process_view(self, request, view_func, view_args, view_kwargs):
        module = view_func.__module__
        if not module.startswith('main_app'):
            return None  # django admin, static, media, etc.
        if module.endswith('.views') and view_func.__name__ in PUBLIC:
            return None
        user = request.user
        if user.is_authenticated:
            if module.endswith('.views') or module.endswith(ALLOWED[user.user_type]):
                return None
            return redirect(reverse(HOME[user.user_type]))
        return redirect(reverse('login_page'))
