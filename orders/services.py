import hmac
import hashlib
import logging
from decimal import Decimal
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from catalog.models import Coupon, InventoryHistory, Product
from storefront.models import SiteSettings
from .models import Order, OrderItem, OrderStatusHistory, Payment

logger = logging.getLogger('orders')


class InsufficientStockError(Exception):
    pass


def razorpay_is_configured():
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def razorpay_mode():
    if settings.RAZORPAY_LIVE_ENABLED and settings.RAZORPAY_KEY_ID.startswith('rzp_live_'):
        return 'live'
    return 'test'


def get_razorpay_client():
    if not razorpay_is_configured():
        return None
    import razorpay
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def verify_razorpay_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
    """Verify Razorpay payment signature using HMAC-SHA256 on backend."""
    if not settings.RAZORPAY_KEY_SECRET:
        return False
    message = f'{razorpay_order_id}|{razorpay_payment_id}'.encode('utf-8')
    secret = settings.RAZORPAY_KEY_SECRET.encode('utf-8')
    expected = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, razorpay_signature or '')


def calculate_gst_split(taxable_amount, customer_state, site_settings):
    """Calculate CGST/SGST (intra-state) or IGST (inter-state) only when GST is enabled."""
    if not site_settings.gst_enabled or taxable_amount <= 0:
        return {
            'gst_applied': False,
            'gst_rate': Decimal('0.00'),
            'cgst': Decimal('0.00'),
            'sgst': Decimal('0.00'),
            'igst': Decimal('0.00'),
            'total_gst': Decimal('0.00'),
        }
    rate = Decimal(str(site_settings.gst_rate))
    total_gst = ((taxable_amount * rate) / Decimal('100')).quantize(Decimal('0.01'))
    same_state = (customer_state or '').strip().lower() == (site_settings.business_state or '').strip().lower()
    if same_state:
        cgst = (total_gst / Decimal('2')).quantize(Decimal('0.01'))
        sgst = (total_gst - cgst).quantize(Decimal('0.01'))
        igst = Decimal('0.00')
    else:
        cgst = Decimal('0.00')
        sgst = Decimal('0.00')
        igst = total_gst
    return {
        'gst_applied': True,
        'gst_rate': rate,
        'cgst': cgst,
        'sgst': sgst,
        'igst': igst,
        'total_gst': total_gst,
    }


def deduct_order_inventory(order, actor=None):
    """Atomically deduct stock for an order once confirmed. Prevents overselling."""
    with transaction.atomic():
        locked_order = Order.objects.select_for_update().get(pk=order.pk)
        if locked_order.inventory_deducted:
            return
        items = list(locked_order.items.select_related('product'))
        # Verify stock first across all items using row locks
        product_ids = [item.product_id for item in items if item.product_id]
        products_map = {
            p.pk: p
            for p in Product.objects.select_for_update().filter(pk__in=product_ids)
        }
        for item in items:
            product = products_map.get(item.product_id)
            if not product:
                raise InsufficientStockError(f'Product {item.sku} is no longer available.')
            if product.stock_qty < item.quantity:
                raise InsufficientStockError(
                    f'Insufficient stock for {product.name}. Only {product.stock_qty} left.'
                )
        for item in items:
            product = products_map[item.product_id]
            prev = product.stock_qty
            product.stock_qty = prev - item.quantity
            product.sold_count = (product.sold_count or 0) + item.quantity
            product.save(update_fields=['stock_qty', 'sold_count', 'updated_at'])
            InventoryHistory.objects.create(
                product=product,
                change_qty=-item.quantity,
                previous_qty=prev,
                new_qty=product.stock_qty,
                reason=InventoryHistory.REASON_ORDER,
                reference=locked_order.order_number,
                note=f'Deducted for order {locked_order.order_number}',
                actor=actor,
            )
        locked_order.inventory_deducted = True
        locked_order.inventory_restored = False
        locked_order.save(update_fields=['inventory_deducted', 'inventory_restored', 'updated_at'])


def restore_order_inventory(order, reason=InventoryHistory.REASON_CANCEL, actor=None):
    """Restore stock when a confirmed order is cancelled or refunded."""
    with transaction.atomic():
        locked_order = Order.objects.select_for_update().get(pk=order.pk)
        if not locked_order.inventory_deducted or locked_order.inventory_restored:
            return
        for item in locked_order.items.all():
            if not item.product_id:
                continue
            product = Product.objects.select_for_update().filter(pk=item.product_id).first()
            if not product:
                continue
            prev = product.stock_qty
            product.stock_qty = prev + item.quantity
            product.sold_count = max(0, (product.sold_count or 0) - item.quantity)
            product.save(update_fields=['stock_qty', 'sold_count', 'updated_at'])
            InventoryHistory.objects.create(
                product=product,
                change_qty=item.quantity,
                previous_qty=prev,
                new_qty=product.stock_qty,
                reason=reason,
                reference=locked_order.order_number,
                note=f'Restored from order {locked_order.order_number}',
                actor=actor,
            )
        locked_order.inventory_restored = True
        locked_order.save(update_fields=['inventory_restored', 'updated_at'])


def create_order_from_cart(cart, form_data, user=None, payment_method=Order.PAYMENT_COD):
    """Create Order and OrderItems from cart snapshot inside an atomic transaction."""
    site = SiteSettings.get_solo()
    items = list(cart.items.select_related('product'))
    if not items:
        raise ValueError('Your cart is empty.')

    # Validate stock before creating order
    for item in items:
        if not item.product.is_active:
            raise InsufficientStockError(f'{item.product.name} is no longer available.')
        if item.product.stock_qty < item.quantity:
            raise InsufficientStockError(
                f'Only {item.product.stock_qty} unit(s) of {item.product.name} available in stock.'
            )

    totals = cart.get_totals(site_settings=site, payment_method=payment_method)
    gst_info = calculate_gst_split(totals['taxable_amount'], form_data['state'], site)
    final_total = (
        totals['taxable_amount']
        + totals['shipping_fee']
        + totals['cod_fee']
        + gst_info['total_gst']
    ).quantize(Decimal('0.01'))

    is_cod = payment_method == Order.PAYMENT_COD
    with transaction.atomic():
        order = Order.objects.create(
            user=user,
            full_name=form_data['full_name'],
            email=form_data['email'],
            phone=form_data['phone'],
            address_line1=form_data['address_line1'],
            address_line2=form_data.get('address_line2', ''),
            city=form_data['city'],
            state=form_data['state'],
            pin_code=form_data['pin_code'],
            customer_notes=form_data.get('customer_notes', ''),
            status=Order.STATUS_CONFIRMED if is_cod else Order.STATUS_PENDING,
            payment_method=payment_method,
            payment_status=Order.PAY_STATUS_COD_DUE if is_cod else Order.PAY_STATUS_PENDING,
            coupon=cart.coupon if totals['discount'] > 0 else None,
            coupon_code=cart.coupon.code if (cart.coupon and totals['discount'] > 0) else '',
            subtotal=totals['subtotal'],
            discount_amount=totals['discount'],
            shipping_fee=totals['shipping_fee'],
            cod_fee=totals['cod_fee'],
            gst_applied=gst_info['gst_applied'],
            gst_rate=gst_info['gst_rate'],
            cgst_amount=gst_info['cgst'],
            sgst_amount=gst_info['sgst'],
            igst_amount=gst_info['igst'],
            total_amount=final_total,
            is_test_order=(razorpay_mode() != 'live') or is_cod,
        )
        order.ensure_invoice_number()

        for item in items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                product_name=item.product.name,
                sku=item.product.sku,
                hsn_code=item.product.hsn_code,
                unit_price=item.product.price,
                quantity=item.quantity,
                line_total=item.line_total,
            )

        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            note='COD order confirmed by customer.' if is_cod else 'Order created, awaiting Razorpay payment verification.',
            updated_by=user,
        )

        if is_cod:
            deduct_order_inventory(order, actor=user)
            if order.coupon:
                Coupon.objects.filter(pk=order.coupon_id).update(used_count=F('used_count') + 1)
            Payment.objects.create(
                order=order,
                gateway='cod',
                mode='test' if order.is_test_order else 'live',
                amount=order.total_amount,
                status='cod_due',
            )
            # Clear cart on confirmed COD order
            cart.items.all().delete()
            cart.coupon = None
            cart.save(update_fields=['coupon'])

    send_order_email(order, 'Order Received')
    return order


def send_order_email(order, subject_prefix='Order Update'):
    try:
        site = SiteSettings.get_solo()
        subject = f'[{site.brand_name}] {subject_prefix}: {order.order_number}'
        body = (
            f'Hello {order.full_name},\n\n'
            f'Your order {order.order_number} status is now: {order.get_status_display()}.\n'
            f'Payment Method: {order.get_payment_method_display()} ({order.get_payment_status_display()})\n'
            f'Total Amount: ₹{order.total_amount:.2f}\n\n'
            f'Note: Live online payments remain disabled until business verification and gateway approval.\n\n'
            f'Regards,\n{site.brand_name}\n{site.tagline}'
        )
        send_mail(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [order.email],
            fail_silently=True,
        )
    except Exception as exc:
        logger.warning('Failed to send order email for %s: %s', order.order_number, exc)
