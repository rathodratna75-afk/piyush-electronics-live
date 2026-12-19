from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from catalog.models import Coupon, Product
from storefront.models import SiteSettings
from .models import CartItem
from .services import get_or_create_cart


def cart_detail(request):
    cart = get_or_create_cart(request)
    site = SiteSettings.get_solo()
    items = cart.items.select_related('product', 'product__category')
    totals = cart.get_totals(site_settings=site)
    return render(request, 'cart/cart_detail.html', {
        'cart': cart,
        'items': items,
        'totals': totals,
    })


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    buy_now = request.POST.get('buy_now') == '1'

    if product.stock_qty <= 0:
        msg = f'{product.name} is currently out of stock.'
        if is_ajax:
            return JsonResponse({'ok': False, 'message': msg}, status=400)
        messages.error(request, msg)
        return redirect(product.get_absolute_url())

    try:
        qty = max(1, int(request.POST.get('quantity', 1)))
    except ValueError:
        qty = 1

    cart = get_or_create_cart(request)
    item = CartItem.objects.filter(cart=cart, product=product).first()
    desired = qty if not item else item.quantity + qty

    if desired > product.stock_qty:
        capped = product.stock_qty
        msg = f'Only {capped} unit(s) of {product.name} are available in stock.'
        if item:
            item.quantity = capped
            item.save(update_fields=['quantity'])
        else:
            CartItem.objects.create(cart=cart, product=product, quantity=capped)
        if is_ajax:
            return JsonResponse({'ok': False, 'capped': True, 'message': msg, 'cart_count': cart.item_count}, status=400)
        messages.warning(request, msg)
    else:
        if item:
            item.quantity = desired
            item.save(update_fields=['quantity'])
        else:
            CartItem.objects.create(cart=cart, product=product, quantity=desired)
        msg = f'Added {product.name} to your cart.'
        if is_ajax:
            return JsonResponse({'ok': True, 'message': msg, 'cart_count': cart.item_count})
        messages.success(request, msg)

    if buy_now:
        return redirect('orders:checkout')
    return redirect(request.META.get('HTTP_REFERER', 'cart:detail'))


@require_POST
def cart_update(request, item_id):
    cart = get_or_create_cart(request)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    try:
        qty = int(request.POST.get('quantity', 1))
    except ValueError:
        qty = item.quantity

    if qty <= 0:
        item.delete()
        msg = f'Removed {item.product.name} from cart.'
    elif qty > item.product.stock_qty:
        item.quantity = item.product.stock_qty
        item.save(update_fields=['quantity'])
        msg = f'Adjusted quantity to max available stock ({item.product.stock_qty}).'
    else:
        item.quantity = qty
        item.save(update_fields=['quantity'])
        msg = 'Cart updated.'

    site = SiteSettings.get_solo()
    totals = cart.get_totals(site_settings=site)
    if is_ajax:
        return JsonResponse({
            'ok': True,
            'message': msg,
            'cart_count': cart.item_count,
            'subtotal': f'{totals["subtotal"]:.2f}',
            'discount': f'{totals["discount"]:.2f}',
            'shipping_fee': f'{totals["shipping_fee"]:.2f}',
            'gst_amount': f'{totals["gst_amount"]:.2f}',
            'total': f'{totals["total"]:.2f}',
        })
    messages.info(request, msg)
    return redirect('cart:detail')


@require_POST
def cart_remove(request, item_id):
    cart = get_or_create_cart(request)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    name = item.product.name
    item.delete()
    messages.info(request, f'Removed {name} from cart.')
    return redirect('cart:detail')


@require_POST
def apply_coupon(request):
    cart = get_or_create_cart(request)
    code = request.POST.get('code', '').strip().upper()
    if not code:
        messages.error(request, 'Please enter a coupon code.')
        return redirect('cart:detail')
    coupon = Coupon.objects.filter(code=code).first()
    if not coupon:
        messages.error(request, f'Coupon "{code}" was not found.')
        return redirect('cart:detail')
    valid, err = coupon.is_valid_for(cart.subtotal)
    if not valid:
        messages.error(request, err)
        return redirect('cart:detail')
    cart.coupon = coupon
    cart.save(update_fields=['coupon'])
    messages.success(request, f'Coupon {coupon.code} applied!')
    return redirect('cart:detail')


@require_POST
def remove_coupon(request):
    cart = get_or_create_cart(request)
    cart.coupon = None
    cart.save(update_fields=['coupon'])
    messages.info(request, 'Coupon removed.')
    return redirect('cart:detail')
