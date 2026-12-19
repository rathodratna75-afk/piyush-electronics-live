from django.contrib.auth import user_logged_in
from django.db import transaction
from django.dispatch import receiver
from .models import Cart, CartItem


def get_or_create_cart(request):
    """Return DB-backed Cart for logged-in user or anonymous session."""
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
        return cart
    if not request.session.session_key:
        request.session.create()
    session_key = request.session.session_key
    cart, _ = Cart.objects.get_or_create(user=None, session_key=session_key)
    return cart


@receiver(user_logged_in)
def merge_guest_cart_on_login(sender, request, user, **kwargs):
    """Merge anonymous session cart items into the user's DB cart upon login."""
    if request is None:
        return
    # During login Django cycles the session key; check pre-login key if stashed,
    # or query any guest cart matching current session key.
    session_key = request.session.get('_pre_login_session_key') or request.session.session_key
    if not session_key:
        return
    guest_cart = Cart.objects.filter(user=None, session_key=session_key).first()
    if not guest_cart:
        return
    with transaction.atomic():
        user_cart, _ = Cart.objects.get_or_create(user=user)
        for g_item in guest_cart.items.select_related('product'):
            if not g_item.product.is_active or g_item.product.stock_qty <= 0:
                continue
            existing = CartItem.objects.filter(cart=user_cart, product=g_item.product).first()
            if existing:
                new_qty = min(existing.quantity + g_item.quantity, g_item.product.stock_qty)
                existing.quantity = new_qty
                existing.save(update_fields=['quantity'])
            else:
                CartItem.objects.create(
                    cart=user_cart,
                    product=g_item.product,
                    quantity=min(g_item.quantity, g_item.product.stock_qty),
                )
        if guest_cart.coupon and not user_cart.coupon:
            user_cart.coupon = guest_cart.coupon
            user_cart.save(update_fields=['coupon'])
        guest_cart.delete()
