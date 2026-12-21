import json
from django.conf import settings
from django.contrib import messages
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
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


def manifest_webmanifest(request):
    site = SiteSettings.get_solo()
    manifest = {
        'name': site.brand_name,
        'short_name': 'Piyush Elec',
        'description': site.tagline,
        'start_url': '/',
        'scope': '/',
        'display': 'standalone',
        'orientation': 'portrait-primary',
        'background_color': '#f3f7fc',
        'theme_color': '#0284c7',
        'icons': [
            {
                'src': static('img/icons/icon-192.png'),
                'sizes': '192x192',
                'type': 'image/png',
                'purpose': 'any',
            },
            {
                'src': static('img/icons/icon-512.png'),
                'sizes': '512x512',
                'type': 'image/png',
                'purpose': 'any',
            },
            {
                'src': static('img/icons/icon-maskable-512.png'),
                'sizes': '512x512',
                'type': 'image/png',
                'purpose': 'maskable',
            },
        ],
        'shortcuts': [
            {'name': 'All Products', 'url': '/products/'},
            {'name': 'Categories', 'url': '/categories/'},
            {'name': 'Shopping Cart', 'url': '/cart/'},
            {'name': 'Track Order', 'url': '/orders/track/'},
        ],
    }
    return HttpResponse(json.dumps(manifest), content_type='application/manifest+json')


def service_worker_js(request):
    sw_code = f"""
const CACHE_NAME = 'piyush-elec-v1';
const OFFLINE_URL = '/offline/';
const PRECACHE_URLS = [
  OFFLINE_URL,
  '{static('css/theme.css')}',
  '{static('js/app.js')}',
  '{static('img/logo.svg')}',
  '{static('img/icons/icon-192.png')}',
  '{static('img/icons/icon-512.png')}'
];

self.addEventListener('install', (event) => {{
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting())
  );
}});

self.addEventListener('activate', (event) => {{
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
}});

self.addEventListener('fetch', (event) => {{
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Never cache dynamic admin/cart/account/checkout/API responses
  if (/^\\/(manage|admin|cart|orders|accounts|api)\\//.test(url.pathname)) {{
    return;
  }}

  // Cache-first for static assets
  if (url.pathname.startsWith('/static/')) {{
    event.respondWith(
      caches.match(req).then((cached) => cached || fetch(req).then((res) => {{
        const copy = res.clone();
        caches.open(CACHE_NAME).then((c) => c.put(req, copy));
        return res;
      }}))
    );
    return;
  }}

  // Network-first for HTML pages with offline fallback
  event.respondWith(
    fetch(req).catch(() => caches.match(req).then((m) => m || caches.match(OFFLINE_URL)))
  );
}});
"""
    resp = HttpResponse(sw_code.strip(), content_type='application/javascript')
    resp['Service-Worker-Allowed'] = '/'
    resp['Cache-Control'] = 'no-cache'
    return resp


def offline_page(request):
    return render(request, 'storefront/offline.html')


def custom_404(request, exception):
    return render(request, '404.html', status=404)


def custom_500(request):
    return render(request, '500.html', status=500)
