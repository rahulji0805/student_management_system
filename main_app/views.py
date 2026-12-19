import json
import urllib.parse
import urllib.request

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import ProfileForm
from .middleware import HOME


def healthz(request):
    """Liveness + DB check for the hosting platform."""
    try:
        connection.ensure_connection()
    except Exception:
        return HttpResponse('db down', status=503, content_type='text/plain')
    return HttpResponse('ok', content_type='text/plain')


def _captcha_ok(request):
    if not settings.RECAPTCHA_SECRET_KEY:
        return True
    data = urllib.parse.urlencode({'secret': settings.RECAPTCHA_SECRET_KEY,
                                   'response': request.POST.get('g-recaptcha-response', '')}).encode()
    try:
        with urllib.request.urlopen('https://www.google.com/recaptcha/api/siteverify', data, timeout=5) as r:
            return json.load(r).get('success', False)
    except Exception:
        return False


def _client_ip(request):
    fwd = request.META.get('HTTP_X_FORWARDED_FOR')
    return fwd.split(',')[0].strip() if fwd else request.META.get('REMOTE_ADDR', '')


def _throttle_key(request):
    return f"login-fail:{_client_ip(request)}:{(request.POST.get('email') or '').lower()[:100]}"


def login_page(request):
    if request.user.is_authenticated:
        return redirect(reverse(HOME[request.user.user_type]))
    return render(request, 'login.html', {'site_key': settings.RECAPTCHA_SITE_KEY})


@require_POST
def do_login(request):
    key = _throttle_key(request)
    if cache.get(key, 0) >= settings.LOGIN_MAX_ATTEMPTS:
        messages.error(request, 'Too many failed attempts. Try again in a few minutes.')
        return redirect('login_page')
    if not _captcha_ok(request):
        messages.error(request, 'Captcha verification failed')
        return redirect('login_page')
    user = authenticate(request, email=request.POST.get('email'), password=request.POST.get('password'))
    if user is None:
        cache.set(key, cache.get(key, 0) + 1, settings.LOGIN_LOCKOUT_SECONDS)
        messages.error(request, 'Invalid email or password')
        return redirect('login_page')
    cache.delete(key)
    login(request, user)
    return redirect(reverse(HOME[user.user_type]))


@require_POST
def logout_user(request):
    logout(request)
    return redirect('login_page')


def profile(request):
    """Self-service profile (all roles): name, gender, address, avatar, optional password change."""
    u = request.user
    form = ProfileForm(request.POST or None, request.FILES or None, user=u,
                       initial=dict(first_name=u.first_name, last_name=u.last_name, gender=u.gender, address=u.address))
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        u.first_name, u.last_name, u.gender, u.address = d['first_name'], d['last_name'], d['gender'], d['address']
        if d['profile_pic']:
            u.profile_pic = d['profile_pic']
        if d['new_password']:
            u.set_password(d['new_password'])
        u.save()
        if d['new_password']:
            update_session_auth_hash(request, u)  # keep the user logged in
        messages.success(request, 'Profile updated')
        return redirect('profile')
    return render(request, 'profile.html', {'form': form})
