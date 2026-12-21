from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    icon_class = models.CharField(max_length=80, default='bi-cpu', help_text='Bootstrap Icon class')
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'name']
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)
            slug = base
            idx = 1
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{idx}'
                idx += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('catalog:product_list') + f'?category={self.slug}'


class Brand(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Product(models.Model):
    name = models.CharField(max_length=220)
    slug = models.SlugField(max_length=250, unique=True, blank=True)
    sku = models.CharField(max_length=64, unique=True, db_index=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    brand = models.ForeignKey(Brand, on_delete=models.SET_NULL, null=True, blank=True, related_name='products')

    short_description = models.CharField(max_length=320, blank=True)
    description = models.TextField()
    specifications = models.JSONField(default=dict, blank=True, help_text='Key-value JSON specs dict')

    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    mrp = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    discount_pct = models.PositiveSmallIntegerField(default=0, editable=False)
    hsn_code = models.CharField(max_length=16, default='8542', blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True,
                                   help_text='Optional product-specific GST rate override (%)')

    stock_qty = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=10)
    sold_count = models.PositiveIntegerField(default=0)

    image = models.ImageField(upload_to='products/', blank=True, null=True)
    image_url = models.URLField(max_length=500, blank=True, help_text='Optional direct image URL (https://...)')
    image_static = models.CharField(max_length=255, blank=True, help_text='Optional static image path fallback')

    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    is_bestseller = models.BooleanField(default=False, db_index=True)
    is_new_arrival = models.BooleanField(default=False, db_index=True)
    is_special_offer = models.BooleanField(default=False, db_index=True)
    is_demo = models.BooleanField(
        default=False,
        help_text='Marks demonstration catalogue entries transparently in the UI.',
    )

    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal('0.00'))
    review_count = models.PositiveIntegerField(default=0)

    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.CharField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', 'category']),
            models.Index(fields=['is_active', 'price']),
            models.Index(fields=['is_active', 'discount_pct']),
            models.Index(fields=['is_active', 'stock_qty']),
            models.Index(fields=['name']),
        ]

    def __str__(self):
        return f"{self.name} ({self.sku})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:210] or 'product'
            slug = base
            idx = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{idx}'
                idx += 1
            self.slug = slug
        if self.mrp and self.mrp > 0 and self.price is not None:
            if self.mrp < self.price:
                self.mrp = self.price
            discount = ((Decimal(self.mrp) - Decimal(self.price)) / Decimal(self.mrp)) * Decimal('100')
            self.discount_pct = max(0, min(99, int(round(discount))))
        else:
            self.discount_pct = 0
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('catalog:product_detail', kwargs={'slug': self.slug})

    @property
    def in_stock(self):
        return self.stock_qty > 0

    @property
    def is_low_stock(self):
        return 0 < self.stock_qty <= self.low_stock_threshold

    @property
    def availability_label(self):
        if self.stock_qty <= 0:
            return 'Out of Stock'
        if self.stock_qty <= self.low_stock_threshold:
            return f'Low Stock ({self.stock_qty} left)'
        return 'In Stock'

    @property
    def effective_gst_rate(self):
        return self.gst_rate if self.gst_rate is not None else Decimal('14.00')

    @property
    def price_with_gst(self):
        rate = self.effective_gst_rate
        return (self.price * (Decimal('1') + rate / Decimal('100'))).quantize(Decimal('0.01'))

    @property
    def display_image_url(self):
        if self.image:
            return self.image.url
        if self.image_url:
            return self.image_url
        if self.image_static:
            return settings.STATIC_URL + self.image_static.lstrip('/')
        return None

    def recalculate_rating(self):
        agg = self.reviews.filter(is_approved=True).aggregate(
            avg=Avg('rating'),
            cnt=Count('id'),
        )
        self.rating_avg = Decimal(str(round(agg['avg'] or 0, 2)))
        self.review_count = agg['cnt'] or 0
        self.save(update_fields=['rating_avg', 'review_count'])


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='gallery')
    image = models.ImageField(upload_to='products/gallery/')
    alt_text = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f"Image for {self.product.sku}"


class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=120, blank=True)
    comment = models.TextField()
    is_verified_purchase = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('product', 'user')

    def __str__(self):
        return f"{self.product.sku} - {self.rating}★ by {self.user.username}"


class WishlistItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlisted_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('user', 'product')

    def __str__(self):
        return f"{self.user.username} -> {self.product.sku}"


class Coupon(models.Model):
    DISCOUNT_PERCENT = 'percent'
    DISCOUNT_FIXED = 'fixed'
    DISCOUNT_TYPE_CHOICES = [
        (DISCOUNT_PERCENT, 'Percentage (%)'),
        (DISCOUNT_FIXED, 'Fixed Amount (₹)'),
    ]

    code = models.CharField(max_length=40, unique=True)
    description = models.CharField(max_length=200, blank=True)
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES, default=DISCOUNT_PERCENT)
    value = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    max_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    used_count = models.PositiveIntegerField(default=0)
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def is_valid_for(self, subtotal):
        now = timezone.now()
        if not self.is_active:
            return False, 'This coupon is inactive.'
        if self.valid_from and now < self.valid_from:
            return False, 'This coupon is not active yet.'
        if self.valid_until and now > self.valid_until:
            return False, 'This coupon has expired.'
        if self.usage_limit is not None and self.used_count >= self.usage_limit:
            return False, 'This coupon usage limit has been reached.'
        if subtotal < self.min_order_amount:
            return False, f'Minimum order amount of ₹{self.min_order_amount:.2f} required.'
        return True, ''

    def calculate_discount(self, subtotal):
        valid, _ = self.is_valid_for(subtotal)
        if not valid:
            return Decimal('0.00')
        if self.discount_type == self.DISCOUNT_PERCENT:
            amount = (subtotal * self.value) / Decimal('100')
            if self.max_discount:
                amount = min(amount, self.max_discount)
        else:
            amount = self.value
        return min(amount.quantize(Decimal('0.01')), subtotal)


class InventoryHistory(models.Model):
    REASON_INITIAL = 'initial'
    REASON_ORDER = 'order_confirmed'
    REASON_CANCEL = 'order_cancelled'
    REASON_REFUND = 'order_refunded'
    REASON_RESTOCK = 'restock'
    REASON_ADJUST = 'manual_adjustment'
    REASON_IMPORT = 'csv_import'

    REASON_CHOICES = [
        (REASON_INITIAL, 'Initial Stock'),
        (REASON_ORDER, 'Order Confirmed'),
        (REASON_CANCEL, 'Order Cancelled'),
        (REASON_REFUND, 'Order Refunded'),
        (REASON_RESTOCK, 'Admin Restock'),
        (REASON_ADJUST, 'Manual Adjustment'),
        (REASON_IMPORT, 'CSV Import'),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='inventory_history')
    change_qty = models.IntegerField(help_text='Positive for additions, negative for deductions')
    previous_qty = models.PositiveIntegerField()
    new_qty = models.PositiveIntegerField()
    reason = models.CharField(max_length=30, choices=REASON_CHOICES, default=REASON_ADJUST)
    reference = models.CharField(max_length=100, blank=True, help_text='Order number or batch ref')
    note = models.CharField(max_length=255, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Inventory Histories'

    def __str__(self):
        return f"{self.product.sku}: {self.change_qty:+d} ({self.reason})"
