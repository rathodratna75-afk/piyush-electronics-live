from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from orders.models import OrderItem
from .models import Brand, Category, Product, Review, WishlistItem


def product_list(request):
    qs = Product.objects.filter(is_active=True).select_related('category', 'brand')

    q = request.GET.get('q', '').strip()
    cat_slug = request.GET.get('category', '').strip()
    brand_slug = request.GET.get('brand', '').strip()
    availability = request.GET.get('availability', '').strip()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    min_rating = request.GET.get('rating', '').strip()
    min_discount = request.GET.get('discount', '').strip()
    filter_tag = request.GET.get('tag', '').strip()
    sort = request.GET.get('sort', 'newest').strip()

    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(sku__icontains=q)
            | Q(category__name__icontains=q)
            | Q(brand__name__icontains=q)
            | Q(short_description__icontains=q)
        )
    active_category = None
    if cat_slug:
        active_category = Category.objects.filter(slug=cat_slug, is_active=True).first()
        if active_category:
            qs = qs.filter(category=active_category)
    if brand_slug:
        qs = qs.filter(brand__slug=brand_slug)
    if availability == 'in_stock':
        qs = qs.filter(stock_qty__gt=0)
    elif availability == 'low_stock':
        qs = qs.filter(stock_qty__gt=0, stock_qty__lte=10)
    elif availability == 'out_of_stock':
        qs = qs.filter(stock_qty=0)

    if min_price:
        try:
            qs = qs.filter(price__gte=Decimal(min_price))
        except InvalidOperation:
            pass
    if max_price:
        try:
            qs = qs.filter(price__lte=Decimal(max_price))
        except InvalidOperation:
            pass
    if min_rating:
        try:
            qs = qs.filter(rating_avg__gte=Decimal(min_rating))
        except InvalidOperation:
            pass
    if min_discount:
        try:
            qs = qs.filter(discount_pct__gte=int(min_discount))
        except ValueError:
            pass

    if filter_tag == 'new':
        qs = qs.filter(is_new_arrival=True)
    elif filter_tag == 'bestseller':
        qs = qs.filter(is_bestseller=True)
    elif filter_tag == 'offers':
        qs = qs.filter(is_special_offer=True)
    elif filter_tag == 'featured':
        qs = qs.filter(is_featured=True)

    sort_map = {
        'newest': '-created_at',
        'price_asc': 'price',
        'price_desc': '-price',
        'discount': '-discount_pct',
        'name_asc': 'name',
        'rating': '-rating_avg',
    }
    qs = qs.order_by(sort_map.get(sort, '-created_at'), 'id')

    paginator = Paginator(qs, 24)
    page_obj = paginator.get_page(request.GET.get('page'))

    categories = Category.objects.filter(is_active=True).annotate(product_count=Count('products'))
    brands = Brand.objects.filter(is_active=True).annotate(product_count=Count('products'))

    wishlist_ids = set()
    if request.user.is_authenticated:
        wishlist_ids = set(
            WishlistItem.objects.filter(user=request.user).values_list('product_id', flat=True)
        )

    # Suggestions when search returns zero results
    no_result_suggestions = []
    if q and page_obj.paginator.count == 0:
        no_result_suggestions = Product.objects.filter(is_active=True, stock_qty__gt=0).order_by('-is_featured', '-is_bestseller')[:8]

    query_params = request.GET.copy()
    query_params.pop('page', None)

    page_titles = {
        'new': 'New Arrivals',
        'bestseller': 'Best Sellers',
        'offers': 'Special Offers & Deals',
        'featured': 'Featured Products',
    }
    heading = active_category.name if active_category else page_titles.get(filter_tag, 'All Electronics Products')

    return render(request, 'catalog/product_list.html', {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'total_count': paginator.count,
        'categories': categories,
        'brands': brands,
        'active_category': active_category,
        'wishlist_ids': wishlist_ids,
        'no_result_suggestions': no_result_suggestions,
        'query_string': query_params.urlencode(),
        'heading': heading,
        'filters': {
            'q': q,
            'category': cat_slug,
            'brand': brand_slug,
            'availability': availability,
            'min_price': min_price,
            'max_price': max_price,
            'rating': min_rating,
            'discount': min_discount,
            'tag': filter_tag,
            'sort': sort,
        },
    })


def category_directory(request):
    categories = Category.objects.filter(is_active=True).annotate(product_count=Count('products'))
    return render(request, 'catalog/categories.html', {'categories': categories})


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('category', 'brand').prefetch_related('gallery'),
        slug=slug,
        is_active=True,
    )
    related_products = Product.objects.filter(
        category=product.category,
        is_active=True,
    ).exclude(pk=product.pk).select_related('category', 'brand')[:8]

    reviews = product.reviews.filter(is_approved=True).select_related('user')
    is_wishlisted = False
    user_review = None
    if request.user.is_authenticated:
        is_wishlisted = WishlistItem.objects.filter(user=request.user, product=product).exists()
        user_review = Review.objects.filter(user=request.user, product=product).first()

    return render(request, 'catalog/product_detail.html', {
        'product': product,
        'related_products': related_products,
        'reviews': reviews,
        'is_wishlisted': is_wishlisted,
        'user_review': user_review,
    })


@login_required
@require_POST
def submit_review(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    try:
        rating = int(request.POST.get('rating', 5))
        rating = max(1, min(5, rating))
    except ValueError:
        rating = 5
    title = request.POST.get('title', '').strip()[:120]
    comment = request.POST.get('comment', '').strip()
    if not comment:
        messages.error(request, 'Please write your review comment.')
        return redirect('catalog:product_detail', slug=slug)

    verified = OrderItem.objects.filter(
        order__user=request.user,
        product=product,
    ).exclude(order__status='cancelled').exists()

    Review.objects.update_or_create(
        product=product,
        user=request.user,
        defaults={
            'rating': rating,
            'title': title,
            'comment': comment,
            'is_verified_purchase': verified,
            'is_approved': True,
        },
    )
    product.recalculate_rating()
    messages.success(request, 'Thank you! Your review has been published.')
    return redirect('catalog:product_detail', slug=slug)


@login_required
@require_POST
def toggle_wishlist(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    item = WishlistItem.objects.filter(user=request.user, product=product).first()
    if item:
        item.delete()
        added = False
        msg = f'Removed {product.name} from wishlist.'
    else:
        WishlistItem.objects.create(user=request.user, product=product)
        added = True
        msg = f'Added {product.name} to wishlist.'
    count = WishlistItem.objects.filter(user=request.user).count()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'added': added, 'message': msg, 'wishlist_count': count})
    messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', product.get_absolute_url()))


def live_search_suggestions(request):
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'results': [], 'query': q})
    matches = Product.objects.filter(is_active=True).filter(
        Q(name__icontains=q)
        | Q(sku__icontains=q)
        | Q(category__name__icontains=q)
        | Q(brand__name__icontains=q)
    ).select_related('category')[:8]
    data = [
        {
            'id': p.id,
            'name': p.name,
            'sku': p.sku,
            'category': p.category.name,
            'price': f'{p.price:.2f}',
            'in_stock': p.in_stock,
            'is_demo': p.is_demo,
            'url': p.get_absolute_url(),
            'image': p.display_image_url or '',
        }
        for p in matches
    ]
    return JsonResponse({'results': data, 'query': q})
