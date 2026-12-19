import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from catalog.models import Coupon, Product


def generate_order_number():
    date_part = timezone.now().strftime('%Y%m%d')
    rand_part = uuid.uuid4().hex[:6].upper()
    return f'PE-{date_part}-{rand_part}'


class Order(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_PROCESSING = 'processing'
    STATUS_PACKED = 'packed'
    STATUS_SHIPPED = 'shipped'
    STATUS_OUT_FOR_DELIVERY = 'out_for_delivery'
    STATUS_DELIVERED = 'delivered'
    STATUS_CANCELLED = 'cancelled'
    STATUS_REFUNDED = 'refunded'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_PROCESSING, 'Processing'),
        (STATUS_PACKED, 'Packed'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_OUT_FOR_DELIVERY, 'Out for Delivery'),
        (STATUS_DELIVERED, 'Delivered'),
        (STATUS_CANCELLED, 'Cancelled'),
        (STATUS_REFUNDED, 'Refunded'),
    ]

    PAYMENT_RAZORPAY = 'razorpay'
    PAYMENT_UPI = 'upi'
    PAYMENT_CARD = 'card'
    PAYMENT_COD = 'cod'
    PAYMENT_METHOD_CHOICES = [
        (PAYMENT_RAZORPAY, 'Razorpay (UPI / Card / NetBanking)'),
        (PAYMENT_UPI, 'UPI via Razorpay'),
        (PAYMENT_CARD, 'Debit / Credit Card via Razorpay'),
        (PAYMENT_COD, 'Cash on Delivery (COD)'),
    ]

    PAY_STATUS_PENDING = 'pending'
    PAY_STATUS_PAID = 'paid'
    PAY_STATUS_FAILED = 'failed'
    PAY_STATUS_REFUNDED = 'refunded'
    PAY_STATUS_COD_DUE = 'cod_due'
    PAY_STATUS_CHOICES = [
        (PAY_STATUS_PENDING, 'Pending'),
        (PAY_STATUS_PAID, 'Paid'),
        (PAY_STATUS_FAILED, 'Failed'),
        (PAY_STATUS_REFUNDED, 'Refunded'),
        (PAY_STATUS_COD_DUE, 'COD Due on Delivery'),
    ]

    order_number = models.CharField(max_length=32, unique=True, default=generate_order_number, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')

    # Customer snapshot
    full_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=10)
    customer_notes = models.TextField(blank=True)

    # Order & payment status
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default=PAYMENT_COD)
    payment_status = models.CharField(max_length=20, choices=PAY_STATUS_CHOICES, default=PAY_STATUS_PENDING)

    # Pricing snapshot (INR)
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True)
    coupon_code = models.CharField(max_length=40, blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    cod_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    gst_applied = models.BooleanField(default=False)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    cgst_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    sgst_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    igst_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    # Inventory & tracking
    inventory_deducted = models.BooleanField(default=False)
    inventory_restored = models.BooleanField(default=False)
    courier_name = models.CharField(max_length=100, blank=True)
    tracking_number = models.CharField(max_length=100, blank=True)
    invoice_number = models.CharField(max_length=40, blank=True)
    is_test_order = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.order_number

    @property
    def can_cancel_by_customer(self):
        return self.status in (self.STATUS_PENDING, self.STATUS_CONFIRMED, self.STATUS_PROCESSING)

    @property
    def total_gst(self):
        return (self.cgst_amount + self.sgst_amount + self.igst_amount).quantize(Decimal('0.01'))

    def ensure_invoice_number(self):
        if not self.invoice_number:
            self.invoice_number = f"INV-{self.order_number}"
            self.save(update_fields=['invoice_number'])
        return self.invoice_number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField(max_length=220)
    sku = models.CharField(max_length=64)
    hsn_code = models.CharField(max_length=16, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        return f"{self.order.order_number} | {self.sku} x {self.quantity}"


class Payment(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments')
    gateway = models.CharField(max_length=30, default='razorpay')
    mode = models.CharField(max_length=16, default='test', help_text='test or live')
    razorpay_order_id = models.CharField(max_length=100, blank=True, db_index=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, db_index=True)
    razorpay_signature = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default='INR')
    status = models.CharField(max_length=30, default='created')
    failure_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # IMPORTANT: Never store card numbers, CVV, or UPI PINs anywhere in this model.

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.order.order_number} | {self.gateway} ({self.status})"


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_history')
    status = models.CharField(max_length=24, choices=Order.STATUS_CHOICES)
    note = models.CharField(max_length=255, blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Order Status Histories'

    def __str__(self):
        return f"{self.order.order_number} -> {self.status}"
