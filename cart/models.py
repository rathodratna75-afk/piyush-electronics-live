from decimal import Decimal
from django.conf import settings
from django.db import models
from catalog.models import Coupon, Product


class Cart(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='cart',
    )
    session_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        owner = self.user.username if self.user else f'guest:{self.session_key}'
        return f"Cart ({owner})"

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self):
        total = Decimal('0.00')
        for item in self.items.select_related('product'):
            total += item.line_total
        return total.quantize(Decimal('0.01'))

    def get_totals(self, site_settings=None, payment_method=''):
        subtotal = self.subtotal
        discount = Decimal('0.00')
        coupon_error = ''
        if self.coupon:
            valid, err = self.coupon.is_valid_for(subtotal)
            if valid:
                discount = self.coupon.calculate_discount(subtotal)
            else:
                coupon_error = err

        taxable_amount = max(Decimal('0.00'), subtotal - discount)

        free_threshold = Decimal(str(getattr(site_settings, 'free_shipping_threshold', settings.BUSINESS_DEFAULTS['free_shipping_threshold'])))
        flat_shipping = Decimal(str(getattr(site_settings, 'flat_shipping_fee', settings.BUSINESS_DEFAULTS['flat_shipping_fee'])))
        cod_fee_cfg = Decimal(str(getattr(site_settings, 'cod_fee', settings.BUSINESS_DEFAULTS['cod_fee'])))
        gst_enabled = bool(getattr(site_settings, 'gst_enabled', settings.BUSINESS_DEFAULTS['gst_enabled']))
        gst_rate = Decimal(str(getattr(site_settings, 'gst_rate', settings.BUSINESS_DEFAULTS['gst_rate'])))

        if taxable_amount == 0:
            shipping_fee = Decimal('0.00')
        elif taxable_amount >= free_threshold:
            shipping_fee = Decimal('0.00')
        else:
            shipping_fee = flat_shipping

        cod_fee = cod_fee_cfg if (payment_method == 'cod' and taxable_amount > 0) else Decimal('0.00')

        gst_amount = Decimal('0.00')
        if gst_enabled and taxable_amount > 0:
            # Tax calculated on top when GST is enabled and configured by business
            gst_amount = ((taxable_amount * gst_rate) / Decimal('100')).quantize(Decimal('0.01'))

        total = (taxable_amount + shipping_fee + cod_fee + gst_amount).quantize(Decimal('0.01'))
        amount_for_free_shipping = max(Decimal('0.00'), free_threshold - taxable_amount)

        return {
            'subtotal': subtotal,
            'discount': discount,
            'coupon_error': coupon_error,
            'taxable_amount': taxable_amount,
            'shipping_fee': shipping_fee,
            'cod_fee': cod_fee,
            'gst_enabled': gst_enabled,
            'gst_rate': gst_rate,
            'gst_amount': gst_amount,
            'total': total,
            'free_shipping_threshold': free_threshold,
            'amount_for_free_shipping': amount_for_free_shipping,
            'item_count': self.item_count,
        }


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('cart', 'product')
        ordering = ['added_at']

    def __str__(self):
        return f"{self.product.sku} x {self.quantity}"

    @property
    def unit_price(self):
        return self.product.price

    @property
    def line_total(self):
        return (self.product.price * self.quantity).quantize(Decimal('0.01'))
