from catalog.models import Category, WishlistItem
from cart.services import get_or_create_cart
from .models import SiteSettings


def site_context(request):
    site = SiteSettings.get_solo()
    nav_categories = Category.objects.filter(is_active=True)[:12]
    all_categories = Category.objects.filter(is_active=True)
    cart_count = 0
    wishlist_count = 0
    try:
        cart = get_or_create_cart(request)
        cart_count = cart.item_count
    except Exception:
        cart_count = 0
    if request.user.is_authenticated:
        try:
            wishlist_count = WishlistItem.objects.filter(user=request.user).count()
        except Exception:
            wishlist_count = 0

    return {
        'site_settings': site,
        'nav_categories': nav_categories,
        'all_categories': all_categories,
        'cart_count': cart_count,
        'wishlist_count': wishlist_count,
    }
