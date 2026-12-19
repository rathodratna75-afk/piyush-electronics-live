import json
import uuid
from django import forms
from django.utils import timezone
from catalog.models import Brand, Category, Coupon, Product
from storefront.models import SiteBanner, SiteSettings


class ProductForm(forms.ModelForm):
    new_category = forms.CharField(
        required=False,
        max_length=120,
        label='Or Create New Category',
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Solar Modules (optional)'}),
    )
    new_brand = forms.CharField(
        required=False,
        max_length=120,
        label='Or Create New Brand',
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Generic / Custom (optional)'}),
    )
    specifications_text = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': '{"Voltage": "5V", "Interface": "I2C"}'}),
        label='Specifications (JSON)',
    )

    class Meta:
        model = Product
        fields = (
            'name', 'sku', 'category', 'brand', 'short_description', 'description',
            'price', 'mrp', 'hsn_code', 'gst_rate', 'stock_qty', 'low_stock_threshold',
            'image', 'image_url', 'is_active', 'is_featured', 'is_bestseller', 'is_new_arrival',
            'is_special_offer', 'is_demo', 'meta_title', 'meta_description',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make SKU optional so admins can quickly add a material and auto-generate SKU
        self.fields['sku'].required = False
        self.fields['category'].required = False
        self.fields['mrp'].required = False
        self.fields['low_stock_threshold'].required = False
        if self.instance and self.instance.pk and self.instance.specifications:
            self.fields['specifications_text'].initial = json.dumps(self.instance.specifications, indent=2)

    def clean_sku(self):
        sku = (self.cleaned_data.get('sku') or '').strip().upper()
        if not sku:
            if self.instance and self.instance.pk:
                return self.instance.sku
            date_tag = timezone.now().strftime('%y%m%d')
            sku = f'MAT-{date_tag}-{uuid.uuid4().hex[:5].upper()}'
        qs = Product.objects.filter(sku=sku)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(f'SKU "{sku}" already exists. Leave blank to auto-generate.')
        return sku

    def clean(self):
        cleaned = super().clean()
        cat = cleaned.get('category')
        new_cat = (cleaned.get('new_category') or '').strip()
        if not cat and not new_cat:
            self.add_error('category', 'Select an existing category or enter a new category name.')
        price = cleaned.get('price')
        mrp = cleaned.get('mrp')
        if price and not mrp:
            cleaned['mrp'] = price
        return cleaned

    def clean_image_url(self):
        url = (self.cleaned_data.get('image_url') or '').strip()
        if url and not url.lower().startswith(('http://', 'https://')):
            raise forms.ValidationError('Image link must start with http:// or https://')
        return url

    def clean_specifications_text(self):
        raw = self.cleaned_data.get('specifications_text', '').strip()
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise forms.ValidationError('Specifications must be a JSON object (key-value pairs).')
            return data
        except json.JSONDecodeError as exc:
            raise forms.ValidationError(f'Invalid JSON format: {exc}')

    def save(self, commit=True):
        obj = super().save(commit=False)
        new_cat = (self.cleaned_data.get('new_category') or '').strip()
        if new_cat:
            cat, _ = Category.objects.get_or_create(name=new_cat)
            obj.category = cat
        new_brand = (self.cleaned_data.get('new_brand') or '').strip()
        if new_brand:
            brand, _ = Brand.objects.get_or_create(name=new_brand)
            obj.brand = brand
        if not obj.sku:
            obj.sku = f'MAT-{timezone.now().strftime("%y%m%d")}-{uuid.uuid4().hex[:5].upper()}'
        if not obj.mrp or obj.mrp < obj.price:
            obj.mrp = obj.price
        if obj.low_stock_threshold is None:
            obj.low_stock_threshold = 10
        obj.specifications = self.cleaned_data.get('specifications_text', {})
        if commit:
            obj.save()
        return obj


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ('name', 'description', 'icon_class', 'sort_order', 'is_active')


class BrandForm(forms.ModelForm):
    class Meta:
        model = Brand
        fields = ('name', 'description', 'website', 'is_active')


class CouponForm(forms.ModelForm):
    class Meta:
        model = Coupon
        fields = ('code', 'description', 'discount_type', 'value', 'min_order_amount', 'max_discount', 'usage_limit', 'valid_until', 'is_active')
        widgets = {
            'valid_until': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }


class BannerForm(forms.ModelForm):
    class Meta:
        model = SiteBanner
        fields = ('title', 'subtitle', 'badge_text', 'cta_label', 'cta_url', 'image', 'sort_order', 'is_active')


class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = (
            'brand_name', 'tagline', 'owner_name', 'announcement_bar_text', 'announcement_bar_active',
            'support_email', 'support_phone', 'whatsapp_number', 'business_address', 'business_hours',
            'gst_enabled', 'gstin', 'business_state', 'gst_rate',
            'free_shipping_threshold', 'flat_shipping_fee', 'cod_enabled', 'cod_fee', 'about_intro',
        )
