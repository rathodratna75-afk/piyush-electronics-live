import logging
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from accounts.models import Address
from cart.services import get_or_create_cart
from catalog.models import Coupon, InventoryHistory
from storefront.models import SiteSettings
from .forms import CheckoutForm
from .models import Order, OrderStatusHistory, Payment
from .services import (
    InsufficientStockError,
    create_order_from_cart,
    deduct_order_inventory,
    get_razorpay_client,
    razorpay_is_configured,
    razorpay_mode,
    restore_order_inventory,
    send_order_email,
    verify_razorpay_signature,
)

logger = logging.getLogger('orders')


def checkout_view(request):
    cart = get_or_create_cart(request)
    items = list(cart.items.select_related('product'))
    if not items:
        messages.warning(request, 'Your shopping cart is empty.')
        return redirect('cart:detail')

    site = SiteSettings.get_solo()
    saved_addresses = request.user.addresses.all() if request.user.is_authenticated else []
    selected_pay = request.POST.get('payment_method', Order.PAYMENT_COD)
    totals = cart.get_totals(site_settings=site, payment_method=selected_pay)

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            pm = form.cleaned_data['payment_method']
            if pm == Order.PAYMENT_COD and not site.cod_enabled:
                messages.error(request, 'Cash on Delivery is currently disabled.')
                return redirect('orders:checkout')

            online_methods = (Order.PAYMENT_RAZORPAY, Order.PAYMENT_UPI, Order.PAYMENT_CARD)
            if pm in online_methods and not razorpay_is_configured():
                messages.warning(
                    request,
                    'Razorpay test keys are not configured in .env yet. Please add RAZORPAY_KEY_ID and '
                    'RAZORPAY_KEY_SECRET (Test Mode) or choose Cash on Delivery to test order placement. '
                    'We never simulate fake payment success.',
                )
                return redirect('orders:checkout')

            try:
                order = create_order_from_cart(
                    cart=cart,
                    form_data=form.cleaned_data,
                    user=request.user if request.user.is_authenticated else None,
                    payment_method=pm,
                )
            except (InsufficientStockError, ValueError) as exc:
                messages.error(request, str(exc))
                return redirect('cart:detail')

            if pm == Order.PAYMENT_COD:
                request.session['last_order_number'] = order.order_number
                messages.success(request, f'Order {order.order_number} confirmed (Cash on Delivery)!')
                return redirect('orders:confirmation', order_number=order.order_number)

            # Online Razorpay flow (official SDK + test mode enforced unless live approved)
            client = get_razorpay_client()
            try:
                paise_amount = int((order.total_amount * Decimal('100')).quantize(Decimal('1')))
                rp_order = client.order.create({
                    'amount': paise_amount,
                    'currency': 'INR',
                    'receipt': order.order_number,
                    'notes': {'order_number': order.order_number, 'mode': razorpay_mode()},
                })
                Payment.objects.create(
                    order=order,
                    gateway='razorpay',
                    mode=razorpay_mode(),
                    razorpay_order_id=rp_order['id'],
                    amount=order.total_amount,
                    status='created',
                )
                request.session['last_order_number'] = order.order_number
                return redirect('orders:razorpay_pay', order_number=order.order_number)
            except Exception as exc:
                logger.exception('Razorpay order creation failed: %s', exc)
                order.payment_status = Order.PAY_STATUS_FAILED
                order.status = Order.STATUS_CANCELLED
                order.save(update_fields=['payment_status', 'status'])
                OrderStatusHistory.objects.create(
                    order=order,
                    status=Order.STATUS_CANCELLED,
                    note='Payment gateway initialization failed.',
                )
                messages.error(request, 'Unable to initialize Razorpay payment session. Please try again or use COD.')
                return redirect('orders:checkout')
    else:
        initial = {}
        if request.user.is_authenticated:
            initial['full_name'] = request.user.get_full_name()
            initial['email'] = request.user.email
            default_addr = saved_addresses.filter(is_default=True).first() or saved_addresses.first()
            if default_addr:
                initial.update({
                    'full_name': default_addr.full_name,
                    'phone': default_addr.phone,
                    'address_line1': default_addr.address_line1,
                    'address_line2': default_addr.address_line2,
                    'city': default_addr.city,
                    'state': default_addr.state,
                    'pin_code': default_addr.pin_code,
                })
        form = CheckoutForm(initial=initial)

    return render(request, 'orders/checkout.html', {
        'form': form,
        'cart': cart,
        'items': items,
        'totals': totals,
        'saved_addresses': saved_addresses,
        'razorpay_configured': razorpay_is_configured(),
        'razorpay_mode': razorpay_mode(),
        'cod_enabled': site.cod_enabled,
        'cod_fee': site.cod_fee,
    })


def razorpay_pay_view(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if not _can_view_order(request, order):
        return HttpResponseForbidden('Not authorized to access this order.')
    payment = order.payments.filter(gateway='razorpay').order_by('-created_at').first()
    if not payment or not razorpay_is_configured():
        messages.error(request, 'Payment session not available.')
        return redirect('orders:detail', order_number=order.order_number)
    return render(request, 'orders/razorpay_pay.html', {
        'order': order,
        'payment': payment,
        'razorpay_key_id': settings.RAZORPAY_KEY_ID,
        'amount_paise': int((order.total_amount * Decimal('100')).quantize(Decimal('1'))),
        'razorpay_mode': razorpay_mode(),
    })


@require_POST
@csrf_protect
def razorpay_verify_view(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    rp_order_id = request.POST.get('razorpay_order_id', '').strip()
    rp_payment_id = request.POST.get('razorpay_payment_id', '').strip()
    rp_signature = request.POST.get('razorpay_signature', '').strip()

    payment = Payment.objects.filter(order=order, razorpay_order_id=rp_order_id).first()
    if not payment:
        messages.error(request, 'Invalid payment reference.')
        return redirect('orders:detail', order_number=order.order_number)

    if not verify_razorpay_signature(rp_order_id, rp_payment_id, rp_signature):
        payment.status = 'failed'
        payment.failure_reason = 'HMAC signature verification failed on backend.'
        payment.save(update_fields=['status', 'failure_reason', 'updated_at'])
        order.payment_status = Order.PAY_STATUS_FAILED
        order.save(update_fields=['payment_status', 'updated_at'])
        messages.error(request, 'Payment verification failed. No charges were confirmed.')
        return redirect('orders:detail', order_number=order.order_number)

    with transaction.atomic():
        payment.razorpay_payment_id = rp_payment_id
        payment.razorpay_signature = rp_signature
        payment.status = 'captured'
        payment.save(update_fields=['razorpay_payment_id', 'razorpay_signature', 'status', 'updated_at'])

        order.payment_status = Order.PAY_STATUS_PAID
        order.status = Order.STATUS_CONFIRMED
        order.save(update_fields=['payment_status', 'status', 'updated_at'])

        try:
            deduct_order_inventory(order, actor=order.user)
        except InsufficientStockError as exc:
            OrderStatusHistory.objects.create(order=order, status=Order.STATUS_PENDING, note=f'Stock conflict after payment: {exc}')
            messages.warning(request, 'Payment verified, but stock changed during checkout. Our team will resolve shortly.')
            return redirect('orders:confirmation', order_number=order.order_number)

        if order.coupon:
            Coupon.objects.filter(pk=order.coupon_id).update(used_count=F('used_count') + 1)

        OrderStatusHistory.objects.create(
            order=order,
            status=Order.STATUS_CONFIRMED,
            note=f'Razorpay payment verified ({razorpay_mode()} mode). Payment ID: {rp_payment_id}',
            updated_by=order.user,
        )

        # Clear cart after verified payment
        cart = get_or_create_cart(request)
        cart.items.all().delete()
        cart.coupon = None
        cart.save(update_fields=['coupon'])

    send_order_email(order, 'Payment Verified & Order Confirmed')
    request.session['last_order_number'] = order.order_number
    messages.success(request, f'Payment verified! Order {order.order_number} is confirmed.')
    return redirect('orders:confirmation', order_number=order.order_number)


def _can_view_order(request, order):
    if request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser or order.user_id == request.user.id):
        return True
    if request.session.get('last_order_number') == order.order_number:
        return True
    if request.session.get(f'tracked_{order.order_number}'):
        return True
    return False


def order_confirmation(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items', 'payments'), order_number=order_number)
    if not _can_view_order(request, order):
        return HttpResponseForbidden('Please sign in or verify your order via Track Order.')
    return render(request, 'orders/confirmation.html', {'order': order})


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    return render(request, 'orders/history.html', {'orders': orders})


def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items', 'payments', 'status_history'),
        order_number=order_number,
    )
    if not _can_view_order(request, order):
        return HttpResponseForbidden('Please sign in or verify your order via Track Order.')
    return render(request, 'orders/detail.html', {'order': order})


@login_required
@require_POST
def cancel_order(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    if not order.can_cancel_by_customer:
        messages.error(request, f'Order {order.order_number} cannot be cancelled at stage "{order.get_status_display()}".')
        return redirect('orders:detail', order_number=order.order_number)

    with transaction.atomic():
        order.status = Order.STATUS_CANCELLED
        order.save(update_fields=['status', 'updated_at'])
        restore_order_inventory(order, reason=InventoryHistory.REASON_CANCEL, actor=request.user)
        OrderStatusHistory.objects.create(
            order=order,
            status=Order.STATUS_CANCELLED,
            note='Cancelled by customer.',
            updated_by=request.user,
        )
    send_order_email(order, 'Order Cancelled')
    messages.info(request, f'Order {order.order_number} has been cancelled and stock restored.')
    return redirect('orders:detail', order_number=order.order_number)


def track_order(request):
    order = None
    error = ''
    if request.method == 'POST':
        order_num = request.POST.get('order_number', '').strip().upper()
        email = request.POST.get('email', '').strip().lower()
        if not order_num or not email:
            error = 'Please enter both your Order Number and Email Address.'
        else:
            order = Order.objects.filter(
                order_number__iexact=order_num,
                email__iexact=email,
            ).prefetch_related('status_history', 'items').first()
            if not order:
                error = 'No matching order was found. Please verify your Order ID and email.'
            else:
                request.session[f'tracked_{order.order_number}'] = True
    return render(request, 'orders/track_order.html', {'order': order, 'error': error})


def invoice_view(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items'), order_number=order_number)
    if not _can_view_order(request, order):
        return HttpResponseForbidden('Not authorized to view this invoice.')
    order.ensure_invoice_number()
    site = SiteSettings.get_solo()
    return render(request, 'orders/invoice.html', {'order': order, 'site': site})
