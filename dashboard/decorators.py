from functools import wraps
from django.contrib import messages
from django.shortcuts import redirect
from accounts.models import UserProfile


def is_dashboard_user(user):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    profile = getattr(user, 'profile', None)
    return bool(profile and profile.is_admin_panel_user)


def admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f'/manage/login/?next={request.path}')
        if not is_dashboard_user(request.user):
            messages.error(request, 'Administrator privileges are required to access the management portal.')
            return redirect('storefront:home')
        return view_func(request, *args, **kwargs)
    return _wrapped
