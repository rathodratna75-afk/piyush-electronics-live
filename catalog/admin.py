from django.contrib import admin
from .models import Brand, Category, Coupon, InventoryHistory, Product, ProductImage, Review, WishlistItem


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('sku', 'name', 'category', 'brand', 'price', 'mrp', 'stock_qty', 'is_active', 'is_demo')
    list_filter = ('category', 'brand', 'is_active', 'is_featured', 'is_demo')
    search_fields = ('name', 'sku', 'description')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductImageInline]


admin.site.register(Category)
admin.site.register(Brand)
admin.site.register(Coupon)
admin.site.register(Review)
admin.site.register(WishlistItem)
admin.site.register(InventoryHistory)
