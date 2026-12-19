import csv
import io
import json
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.models import UserProfile
from catalog.models import Brand, Category, Coupon, InventoryHistory, Product, ProductImage
from orders.models import Order, OrderStatusHistory
from orders.services import restore_order_inventory, send_order_email
from storefront.models import ContactMessage, NewsletterSubscriber, SiteBanner, SiteSettings
from .decorators import admin_required, is_dashboard_user
from .forms import BannerForm, BrandForm, CategoryForm, CouponForm, ProductForm, SiteSettingsForm
from .models import AuditLog, log_admin_action

User = get_user_model()


def dashboard_login(request):
    if request.user.is_authenticated and is_dashboard_user(request.user):
        return redirect('dashboard:home')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if not is_dashboard_user(user):
                messages.error(request, 'This account does not have administrator access.')
                return redirect('dashboard:login')
            login(request, user)
            log_admin_action(request, 'LOGIN', 'User', user.pk, 'Admin signed into management dashboard')
            next_url = request.GET.get('next') or request.POST.get('next') or ''
            if next_url.startswith('/manage/'):
                return redirect(next_url)
            return redirect('dashboard:home')
    else:
        form = AuthenticationForm(request)
    return render(request, 'dashboard/login.html', {'form': form})


@require_POST
def dashboard_logout(request):
    if request.user.is_authenticated:
        log_admin_action(request, 'LOGOUT', 'User', request.user.pk, 'Admin signed out')
    logout(request)
    return redirect('dashboard:login')


@admin_required
def dashboard_home(request):
    total_sales = Order.objects.exclude(
        status__in=[Order.STATUS_CANCELLED, Order.STATUS_REFUNDED]
    ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(status__in=[Order.STATUS_PENDING, Order.STATUS_CONFIRMED, Order.STATUS_PROCESSING]).count()
    total_customers = User.objects.filter(is_staff=False, is_superuser=False).count()
    total_products = Product.objects.count()
    low_stock_count = Product.objects.filter(stock_qty__gt=0, stock_qty__lte=F('low_stock_threshold')).count()
    out_of_stock_count = Product.objects.filter(stock_qty=0).count()
    recent_orders = Order.objects.select_related('user')[:8]
    low_stock_products = Product.objects.filter(stock_qty__lte=F('low_stock_threshold')).select_related('category').order_by('stock_qty')[:8]

    # Chart.js: Last 14 days revenue
    since = timezone.now() - timedelta(days=13)
    daily_qs = (
        Order.objects.filter(created_at__date__gte=since.date())
        .exclude(status__in=[Order.STATUS_CANCELLED, Order.STATUS_REFUNDED])
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(revenue=Sum('total_amount'), orders=Count('id'))
        .order_by('day')
    )
    daily_map = {str(r['day']): float(r['revenue'] or 0) for r in daily_qs}
    chart_labels, chart_revenue = [], []
    for i in range(14):
        d = (since + timedelta(days=i)).date()
        chart_labels.append(d.strftime('%d %b'))
        chart_revenue.append(daily_map.get(str(d), 0.0))

    # Chart.js: Top categories by product count
    top_cats = Category.objects.annotate(cnt=Count('products')).order_by('-cnt')[:8]
    cat_labels = [c.name for c in top_cats]
    cat_counts = [c.cnt for c in top_cats]

    return render(request, 'dashboard/home.html', {
        'total_sales': total_sales,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'total_customers': total_customers,
        'total_products': total_products,
        'low_stock_count': low_stock_count,
        'out_of_stock_count': out_of_stock_count,
        'recent_orders': recent_orders,
        'low_stock_products': low_stock_products,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_revenue_json': json.dumps(chart_revenue),
        'cat_labels_json': json.dumps(cat_labels),
        'cat_counts_json': json.dumps(cat_counts),
        'unread_messages': ContactMessage.objects.filter(is_resolved=False).count(),
    })


@admin_required
def product_list(request):
    qs = Product.objects.select_related('category', 'brand').order_by('-updated_at')
    q = request.GET.get('q', '').strip()
    stock_filter = request.GET.get('stock', '').strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(category__name__icontains=q))
    if stock_filter == 'low':
        qs = qs.filter(stock_qty__gt=0, stock_qty__lte=F('low_stock_threshold'))
    elif stock_filter == 'out':
        qs = qs.filter(stock_qty=0)

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'dashboard/products.html', {
        'page_obj': page_obj,
        'q': q,
        'stock_filter': stock_filter,
        'total_products': Product.objects.count(),
    })


@admin_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            prod = form.save()
            for f in request.FILES.getlist('gallery_images'):
                ProductImage.objects.create(product=prod, image=f, alt_text=prod.name)
            InventoryHistory.objects.create(
                product=prod,
                change_qty=prod.stock_qty,
                previous_qty=0,
                new_qty=prod.stock_qty,
                reason=InventoryHistory.REASON_INITIAL,
                reference='ADMIN-CREATE',
                actor=request.user,
            )
            log_admin_action(request, 'CREATE_PRODUCT', 'Product', prod.pk, f'Created {prod.sku} - {prod.name}')
            messages.success(request, f'Product "{prod.name}" created.')
            return redirect('dashboard:products')
    else:
        form = ProductForm()
    return render(request, 'dashboard/product_form.html', {'form': form, 'mode': 'Create'})


@admin_required
def product_edit(request, pk):
    prod = get_object_or_404(Product, pk=pk)
    old_stock = prod.stock_qty
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=prod)
        if form.is_valid():
            prod = form.save()
            for f in request.FILES.getlist('gallery_images'):
                ProductImage.objects.create(product=prod, image=f, alt_text=prod.name)
            if prod.stock_qty != old_stock:
                InventoryHistory.objects.create(
                    product=prod,
                    change_qty=prod.stock_qty - old_stock,
                    previous_qty=old_stock,
                    new_qty=prod.stock_qty,
                    reason=InventoryHistory.REASON_ADJUST,
                    reference='ADMIN-EDIT',
                    actor=request.user,
                )
            log_admin_action(request, 'UPDATE_PRODUCT', 'Product', prod.pk, f'Updated {prod.sku}')
            messages.success(request, f'Product "{prod.name}" updated.')
            return redirect('dashboard:products')
    else:
        form = ProductForm(instance=prod)
    return render(request, 'dashboard/product_form.html', {'form': form, 'mode': 'Edit', 'product': prod})


@admin_required
@require_POST
def product_delete(request, pk):
    prod = get_object_or_404(Product, pk=pk)
    sku = prod.sku
    prod.delete()
    log_admin_action(request, 'DELETE_PRODUCT', 'Product', pk, f'Deleted {sku}')
    messages.info(request, f'Product {sku} deleted.')
    return redirect('dashboard:products')


@admin_required
def products_export_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="piyush_electronics_products.csv"'
    writer = csv.writer(response)
    writer.writerow(['sku', 'name', 'category', 'brand', 'price', 'mrp', 'stock_qty', 'hsn_code', 'short_description', 'is_active', 'is_demo'])
    for p in Product.objects.select_related('category', 'brand').order_by('sku'):
        writer.writerow([
            p.sku, p.name, p.category.name, p.brand.name if p.brand else '',
            f'{p.price:.2f}', f'{p.mrp:.2f}', p.stock_qty, p.hsn_code,
            p.short_description, p.is_active, p.is_demo,
        ])
    log_admin_action(request, 'EXPORT_CSV', 'Product', '', 'Exported product catalogue CSV')
    return response


@admin_required
def products_import_csv(request):
    if request.method == 'POST' and request.FILES.get('csv_file'):
        csv_file = request.FILES['csv_file']
        if not csv_file.name.lower().endswith('.csv'):
            messages.error(request, 'Please upload a valid .csv file.')
            return redirect('dashboard:products_import_csv')
        try:
            decoded = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded))
            created_cnt = 0
            updated_cnt = 0
            with transaction.atomic():
                for row in reader:
                    sku = (row.get('sku') or '').strip()
                    name = (row.get('name') or '').strip()
                    cat_name = (row.get('category') or 'Electronic Accessories').strip()
                    if not sku or not name:
                        continue
                    cat, _ = Category.objects.get_or_create(name=cat_name)
                    brand = None
                    if (row.get('brand') or '').strip():
                        brand, _ = Brand.objects.get_or_create(name=row['brand'].strip())
                    try:
                        price = Decimal(str(row.get('price', '1')).strip())
                        mrp = Decimal(str(row.get('mrp', price)).strip())
                        stock = max(0, int(str(row.get('stock_qty', '0')).strip() or 0))
                    except (InvalidOperation, ValueError):
                        continue

                    existing = Product.objects.filter(sku=sku).first()
                    if existing:
                        prev = existing.stock_qty
                        existing.name = name
                        existing.category = cat
                        existing.brand = brand
                        existing.price = price
                        existing.mrp = mrp
                        existing.stock_qty = stock
                        existing.save()
                        if stock != prev:
                            InventoryHistory.objects.create(
                                product=existing, change_qty=stock - prev, previous_qty=prev, new_qty=stock,
                                reason=InventoryHistory.REASON_IMPORT, reference='CSV-IMPORT', actor=request.user,
                            )
                        updated_cnt += 1
                    else:
                        p = Product.objects.create(
                            sku=sku, name=name, category=cat, brand=brand,
                            price=price, mrp=mrp, stock_qty=stock,
                            hsn_code=(row.get('hsn_code') or '8542').strip(),
                            short_description=(row.get('short_description') or '').strip(),
                            description=(row.get('description') or name).strip(),
                            is_active=str(row.get('is_active', 'True')).strip().lower() not in ('false', '0', 'no'),
                            is_demo=str(row.get('is_demo', 'False')).strip().lower() in ('true', '1', 'yes'),
                        )
                        InventoryHistory.objects.create(
                            product=p, change_qty=stock, previous_qty=0, new_qty=stock,
                            reason=InventoryHistory.REASON_IMPORT, reference='CSV-IMPORT', actor=request.user,
                        )
                        created_cnt += 1
            log_admin_action(request, 'IMPORT_CSV', 'Product', '', f'Imported CSV: {created_cnt} created, {updated_cnt} updated')
            messages.success(request, f'CSV import complete: {created_cnt} created, {updated_cnt} updated.')
            return redirect('dashboard:products')
        except Exception as exc:
            messages.error(request, f'CSV import failed: {exc}')
    return render(request, 'dashboard/products_import.html')


@admin_required
def category_manage(request):
    categories = Category.objects.annotate(product_count=Count('products')).order_by('sort_order', 'name')
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = form.save()
            log_admin_action(request, 'CREATE_CATEGORY', 'Category', cat.pk, f'Created {cat.name}')
            messages.success(request, f'Category "{cat.name}" added.')
            return redirect('dashboard:categories')
    else:
        form = CategoryForm()
    return render(request, 'dashboard/categories.html', {'categories': categories, 'form': form})


@admin_required
def order_list(request):
    qs = Order.objects.select_related('user').prefetch_related('items')
    status = request.GET.get('status', '').strip()
    q = request.GET.get('q', '').strip()
    if status:
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(Q(order_number__icontains=q) | Q(full_name__icontains=q) | Q(email__icontains=q))
    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'dashboard/orders.html', {
        'page_obj': page_obj,
        'status_choices': Order.STATUS_CHOICES,
        'status_filter': status,
        'q': q,
    })


@admin_required
def order_detail(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items', 'payments', 'status_history'), order_number=order_number)
    if request.method == 'POST':
        new_status = request.POST.get('status', order.status)
        courier_name = request.POST.get('courier_name', '').strip()
        tracking_number = request.POST.get('tracking_number', '').strip()
        note = request.POST.get('note', '').strip()

        old_status = order.status
        order.status = new_status
        order.courier_name = courier_name
        order.tracking_number = tracking_number
        if new_status == Order.STATUS_REFUNDED:
            order.payment_status = Order.PAY_STATUS_REFUNDED
        order.save()

        if new_status in (Order.STATUS_CANCELLED, Order.STATUS_REFUNDED) and old_status != new_status:
            reason = InventoryHistory.REASON_REFUND if new_status == Order.STATUS_REFUNDED else InventoryHistory.REASON_CANCEL
            restore_order_inventory(order, reason=reason, actor=request.user)

        OrderStatusHistory.objects.create(
            order=order,
            status=new_status,
            note=note or f'Updated by {request.user.username} from {old_status} to {new_status}',
            updated_by=request.user,
        )
        log_admin_action(request, 'UPDATE_ORDER', 'Order', order.order_number, f'Status {old_status} -> {new_status}')
        send_order_email(order, 'Order Status Updated')
        messages.success(request, f'Order {order.order_number} updated to {order.get_status_display()}.')
        return redirect('dashboard:order_detail', order_number=order.order_number)

    return render(request, 'dashboard/order_detail.html', {
        'order': order,
        'status_choices': Order.STATUS_CHOICES,
    })


@admin_required
def inventory_view(request):
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        qty_delta = request.POST.get('qty_delta', '0')
        note = request.POST.get('note', '').strip()
        prod = get_object_or_404(Product, pk=product_id)
        try:
            delta = int(qty_delta)
        except ValueError:
            messages.error(request, 'Enter a valid integer quantity adjustment.')
            return redirect('dashboard:inventory')
        prev = prod.stock_qty
        new_qty = max(0, prev + delta)
        prod.stock_qty = new_qty
        prod.save(update_fields=['stock_qty', 'updated_at'])
        InventoryHistory.objects.create(
            product=prod,
            change_qty=new_qty - prev,
            previous_qty=prev,
            new_qty=new_qty,
            reason=InventoryHistory.REASON_RESTOCK if delta > 0 else InventoryHistory.REASON_ADJUST,
            reference='ADMIN-INVENTORY',
            note=note or 'Manual restock/adjustment via dashboard',
            actor=request.user,
        )
        log_admin_action(request, 'INVENTORY_ADJUST', 'Product', prod.sku, f'{prev} -> {new_qty} ({note})')
        messages.success(request, f'Updated stock for {prod.sku}: {prev} → {new_qty}.')
        return redirect('dashboard:inventory')

    low_stock = Product.objects.filter(stock_qty__gt=0, stock_qty__lte=F('low_stock_threshold')).select_related('category').order_by('stock_qty')[:50]
    out_of_stock = Product.objects.filter(stock_qty=0).select_related('category')[:50]
    history = InventoryHistory.objects.select_related('product', 'actor')[:60]
    return render(request, 'dashboard/inventory.html', {
        'low_stock': low_stock,
        'out_of_stock': out_of_stock,
        'history': history,
    })


@admin_required
def customer_list(request):
    customers = User.objects.annotate(order_count=Count('orders')).order_by('-date_joined')
    return render(request, 'dashboard/customers.html', {'customers': customers})


@admin_required
@require_POST
def customer_toggle_active(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user.is_superuser:
        messages.error(request, 'Cannot deactivate a superuser account.')
        return redirect('dashboard:customers')
    user.is_active = not user.is_active
    user.save(update_fields=['is_active'])
    log_admin_action(request, 'TOGGLE_CUSTOMER', 'User', user.pk, f'is_active={user.is_active}')
    messages.info(request, f'Account "{user.username}" is now {"active" if user.is_active else "suspended"}.')
    return redirect('dashboard:customers')


@admin_required
def website_manage(request):
    site = SiteSettings.get_solo()
    banners = SiteBanner.objects.all()
    coupons = Coupon.objects.all()
    subscribers_count = NewsletterSubscriber.objects.filter(is_active=True).count()
    messages_list = ContactMessage.objects.all()[:25]

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'settings':
            s_form = SiteSettingsForm(request.POST, instance=site)
            if s_form.is_valid():
                s_form.save()
                log_admin_action(request, 'UPDATE_SETTINGS', 'SiteSettings', site.pk, 'Updated website settings')
                messages.success(request, 'Website settings saved.')
                return redirect('dashboard:website')
        elif action == 'banner':
            b_form = BannerForm(request.POST, request.FILES)
            if b_form.is_valid():
                b = b_form.save()
                log_admin_action(request, 'CREATE_BANNER', 'SiteBanner', b.pk, b.title)
                messages.success(request, 'Banner created.')
                return redirect('dashboard:website')
        elif action == 'coupon':
            c_form = CouponForm(request.POST)
            if c_form.is_valid():
                c = c_form.save()
                log_admin_action(request, 'CREATE_COUPON', 'Coupon', c.pk, c.code)
                messages.success(request, f'Coupon {c.code} created.')
                return redirect('dashboard:website')

    return render(request, 'dashboard/website.html', {
        'settings_form': SiteSettingsForm(instance=site),
        'banner_form': BannerForm(),
        'coupon_form': CouponForm(),
        'banners': banners,
        'coupons': coupons,
        'subscribers_count': subscribers_count,
        'contact_messages': messages_list,
    })


@admin_required
@require_POST
def delete_coupon(request, pk):
    c = get_object_or_404(Coupon, pk=pk)
    code = c.code
    c.delete()
    log_admin_action(request, 'DELETE_COUPON', 'Coupon', pk, code)
    messages.info(request, f'Coupon {code} deleted.')
    return redirect('dashboard:website')


@admin_required
def audit_logs_view(request):
    logs = AuditLog.objects.select_related('actor')[:100]
    return render(request, 'dashboard/audit_logs.html', {'logs': logs})
