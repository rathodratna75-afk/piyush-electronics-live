from decimal import Decimal
from django.conf import settings
from django.db import models


class SiteSettings(models.Model):
    brand_name = models.CharField(max_length=120, default='PIYUSH ELECTRONICS')
    tagline = models.CharField(max_length=200, default='Powering Innovation, Connecting Ideas.')
    owner_name = models.CharField(max_length=120, default='Piyush Rathod')
    announcement_bar_text = models.CharField(
        max_length=260,
        default='Welcome to PIYUSH ELECTRONICS • Powering Innovation, Connecting Ideas • Call / WhatsApp: +91 9284916868',
    )
    announcement_bar_active = models.BooleanField(default=True)

    support_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=30, blank=True, help_text='Leave blank until official business number is active')
    whatsapp_number = models.CharField(max_length=30, blank=True, help_text='Digits with country code, e.g. 91XXXXXXXXXX')
    business_address = models.TextField(blank=True)
    business_hours = models.CharField(max_length=120, default='Mon – Sat, 10:00 AM – 7:00 PM IST')

    gst_enabled = models.BooleanField(default=False, help_text='Enable only when GST registration and tax rules are active')
    gstin = models.CharField(max_length=30, blank=True)
    business_state = models.CharField(max_length=80, default='Maharashtra')
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))

    free_shipping_threshold = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('999.00'))
    flat_shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('60.00'))
    cod_enabled = models.BooleanField(default=True)
    cod_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('30.00'))

    about_intro = models.TextField(
        blank=True,
        default=(
            'PIYUSH ELECTRONICS is an Indian electronics engineering platform founded by Piyush Rathod, '
            'built for students, makers, embedded engineers, and hardware startups seeking dependable '
            'development boards, sensors, robotics parts, and DIY project kits.'
        ),
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Site Settings'
        verbose_name_plural = 'Site Settings'

    def __str__(self):
        return f"{self.brand_name} Settings"

    @classmethod
    def get_solo(cls):
        d = settings.BUSINESS_DEFAULTS
        obj, _ = cls.objects.get_or_create(
            pk=1,
            defaults={
                'brand_name': d['brand_name'],
                'tagline': d['tagline'],
                'owner_name': d['owner_name'],
                'support_email': d['support_email'],
                'support_phone': d['support_phone'],
                'whatsapp_number': d['whatsapp_number'],
                'business_address': d['business_address'],
                'gstin': d['gstin'],
                'business_state': d['business_state'],
                'gst_enabled': d['gst_enabled'],
                'gst_rate': Decimal(str(d['gst_rate'])),
                'free_shipping_threshold': Decimal(str(d['free_shipping_threshold'])),
                'flat_shipping_fee': Decimal(str(d['flat_shipping_fee'])),
                'cod_enabled': d['cod_enabled'],
                'cod_fee': Decimal(str(d['cod_fee'])),
            },
        )
        return obj


class SiteBanner(models.Model):
    title = models.CharField(max_length=160)
    subtitle = models.CharField(max_length=280, blank=True)
    badge_text = models.CharField(max_length=60, blank=True, default='NEW GENERATION')
    cta_label = models.CharField(max_length=50, default='Shop Catalogue')
    cta_url = models.CharField(max_length=255, default='/products/')
    image = models.ImageField(upload_to='banners/', blank=True, null=True)
    image_static = models.CharField(max_length=255, blank=True, default='img/hero-electronics.jpg')
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return self.title

    @property
    def display_image_url(self):
        if self.image:
            return self.image.url
        if self.image_static:
            return settings.STATIC_URL + self.image_static.lstrip('/')
        return ''


class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-subscribed_at']

    def __str__(self):
        return self.email


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.subject} - {self.email}"
