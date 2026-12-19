from django.conf import settings
from django.contrib import messages
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from catalog.models import Category, Product, Review
from .models import ContactMessage, NewsletterSubscriber, SiteBanner, SiteSettings


def home(request):
    banners = SiteBanner.objects.filter(is_active=True)
    categories = Category.objects.filter(is_active=True).annotate(
        active_count=Count('products')
    ).order_by('sort_order', 'name')

    base_qs = Product.objects.filter(is_active=True).select_related('category', 'brand')
    featured_products = base_qs.filter(is_featured=True)[:8]
    bestselling_products = base_qs.filter(is_bestseller=True)[:8]
    new_arrivals = base_qs.filter(is_new_arrival=True)[:8]
    special_offers = base_qs.filter(is_special_offer=True).order_by('-discount_pct')[:8]
    recommended_products = base_qs.filter(stock_qty__gt=0).order_by('-is_featured', '-discount_pct', 'name')[:8]
    recent_reviews = Review.objects.filter(is_approved=True).select_related('product', 'user')[:6]
    total_products = base_qs.count()

    return render(request, 'storefront/home.html', {
        'banners': banners,
        'categories': categories,
        'featured_products': featured_products,
        'bestselling_products': bestselling_products,
        'new_arrivals': new_arrivals,
        'special_offers': special_offers,
        'recommended_products': recommended_products,
        'recent_reviews': recent_reviews,
        'total_products': total_products,
    })


def about(request):
    total_products = Product.objects.filter(is_active=True).count()
    total_categories = Category.objects.filter(is_active=True).count()
    return render(request, 'storefront/about.html', {
        'total_products': total_products,
        'total_categories': total_categories,
    })


def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        subject = request.POST.get('subject', '').strip()
        message_text = request.POST.get('message', '').strip()

        if not (name and email and subject and message_text):
            messages.error(request, 'Please fill in all required fields.')
        else:
            ContactMessage.objects.create(
                name=name,
                email=email,
                phone=phone,
                subject=subject,
                message=message_text,
            )
            messages.success(request, 'Thank you! Your message has been recorded. Our support team will respond shortly.')
            return redirect('storefront:contact')
    return render(request, 'storefront/contact.html')


@require_POST
def newsletter_subscribe(request):
    email = request.POST.get('email', '').strip().lower()
    if not email or '@' not in email:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'message': 'Please enter a valid email address.'}, status=400)
        messages.error(request, 'Please enter a valid email address.')
        return redirect(request.META.get('HTTP_REFERER', '/'))

    obj, created = NewsletterSubscriber.objects.get_or_create(email=email, defaults={'is_active': True})
    if not created and not obj.is_active:
        obj.is_active = True
        obj.save(update_fields=['is_active'])
    msg = 'Subscribed! You will receive product & electronics project updates.' if created else 'This email is already subscribed.'
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'message': msg})
    messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', '/'))


def faq(request):
    return render(request, 'storefront/faq.html')


def policy_page(request, page):
    templates_map = {
        'return-refund': ('Return & Refund Policy', 'storefront/policies/return_refund.html'),
        'shipping': ('Shipping Policy', 'storefront/policies/shipping.html'),
        'privacy': ('Privacy Policy', 'storefront/policies/privacy.html'),
        'terms': ('Terms & Conditions', 'storefront/policies/terms.html'),
    }
    if page not in templates_map:
        return render(request, '404.html', status=404)
    title, tpl = templates_map[page]
    return render(request, tpl, {'page_title': title})


def robots_txt(request):
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /manage/',
        'Disallow: /admin/',
        'Disallow: /cart/',
        'Disallow: /orders/checkout/',
        'Disallow: /accounts/',
        f'Sitemap: {settings.SITE_URL}/sitemap.xml',
    ]
    return HttpResponse('\n'.join(lines), content_type='text/plain')


def custom_404(request, exception):
    return render(request, '404.html', status=404)


def custom_500(request):
    return render(request, '500.html', status=500)
