from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST
from catalog.models import WishlistItem
from orders.models import Order
from .forms import AddressForm, ProfileUpdateForm, RegisterForm
from .models import Address, UserProfile

User = get_user_model()


def _send_verification_email(request, user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    verify_url = request.build_absolute_uri(reverse('accounts:verify_email', kwargs={'uidb64': uid, 'token': token}))
    send_mail(
        'Verify your email - PIYUSH ELECTRONICS',
        f'Hello {user.first_name or user.username},\n\nPlease verify your email address by visiting:\n{verify_url}\n\nThank you,\nPIYUSH ELECTRONICS',
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=True,
    )


def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:profile')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            pre_session = request.session.session_key
            user = form.save()
            if pre_session:
                request.session['_pre_login_session_key'] = pre_session
            login(request, user)
            _send_verification_email(request, user)
            messages.success(
                request,
                'Account created! A verification link has been sent to your email (printed in server console during local dev).',
            )
            return redirect('accounts:profile')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:profile')
    next_url = request.GET.get('next') or request.POST.get('next') or 'accounts:profile'
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            pre_session = request.session.session_key
            if pre_session:
                request.session['_pre_login_session_key'] = pre_session
            login(request, form.get_user())
            messages.success(request, f'Welcome back, {form.get_user().first_name or form.get_user().username}!')
            if isinstance(next_url, str) and next_url.startswith('/') and not next_url.startswith('//'):
                return redirect(next_url)
            return redirect('accounts:profile')
    else:
        form = AuthenticationForm(request)
    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('storefront:home')


def verify_email(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except Exception:
        user = None
    if user and default_token_generator.check_token(user, token):
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.email_verified = True
        profile.save(update_fields=['email_verified'])
        messages.success(request, 'Your email address has been verified successfully!')
    else:
        messages.error(request, 'This verification link is invalid or has expired.')
    return redirect('accounts:profile' if request.user.is_authenticated else 'accounts:login')


@login_required
@require_POST
def resend_verification(request):
    _send_verification_email(request, request.user)
    messages.info(request, 'Verification email sent (check server console in local dev mode).')
    return redirect('accounts:profile')


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST)
        if form.is_valid():
            new_email = form.cleaned_data['email'].strip().lower()
            if User.objects.filter(email__iexact=new_email).exclude(pk=request.user.pk).exists():
                messages.error(request, 'That email is already used by another account.')
            else:
                email_changed = (new_email != (request.user.email or '').lower())
                request.user.first_name = form.cleaned_data['first_name'].strip()
                request.user.last_name = form.cleaned_data['last_name'].strip()
                request.user.email = new_email
                request.user.save(update_fields=['first_name', 'last_name', 'email'])
                profile.phone = form.cleaned_data['phone'].strip()
                profile.newsletter_subscribed = form.cleaned_data['newsletter_subscribed']
                if email_changed:
                    profile.email_verified = False
                profile.save()
                messages.success(request, 'Profile updated successfully.')
                return redirect('accounts:profile')
    else:
        form = ProfileUpdateForm(initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
            'phone': profile.phone,
            'newsletter_subscribed': profile.newsletter_subscribed,
        })

    recent_orders = Order.objects.filter(user=request.user)[:5]
    addresses_count = request.user.addresses.count()
    wishlist_count = WishlistItem.objects.filter(user=request.user).count()
    return render(request, 'accounts/profile.html', {
        'profile': profile,
        'form': form,
        'recent_orders': recent_orders,
        'addresses_count': addresses_count,
        'wishlist_count': wishlist_count,
    })


@login_required
def address_list(request):
    addresses = request.user.addresses.all()
    if request.method == 'POST':
        form = AddressForm(request.POST)
        if form.is_valid():
            addr = form.save(commit=False)
            addr.user = request.user
            addr.save()
            messages.success(request, 'Address saved successfully.')
            return redirect('accounts:addresses')
    else:
        form = AddressForm(initial={'full_name': request.user.get_full_name()})
    return render(request, 'accounts/addresses.html', {'addresses': addresses, 'form': form})


@login_required
@require_POST
def address_delete(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    addr.delete()
    messages.info(request, 'Address removed.')
    return redirect('accounts:addresses')


@login_required
@require_POST
def address_set_default(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    addr.is_default = True
    addr.save()
    messages.success(request, f'"{addr.label}" set as default delivery address.')
    return redirect('accounts:addresses')


@login_required
def wishlist_view(request):
    items = WishlistItem.objects.filter(user=request.user).select_related('product', 'product__category', 'product__brand')
    return render(request, 'accounts/wishlist.html', {'items': items})


@login_required
def change_password_view(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Your password has been updated.')
            return redirect('accounts:profile')
    else:
        form = PasswordChangeForm(request.user)
    return render(request, 'accounts/change_password.html', {'form': form})
