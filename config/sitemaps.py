from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from catalog.models import Category, Product


class StaticViewSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return ['storefront:home', 'storefront:about', 'storefront:contact', 'storefront:faq', 'catalog:product_list', 'catalog:categories']

    def location(self, item):
        return reverse(item)


class CategorySitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        return Category.objects.filter(is_active=True)


class ProductSitemap(Sitemap):
    changefreq = 'daily'
    priority = 0.6

    def items(self):
        return Product.objects.filter(is_active=True)

    def lastmod(self, obj):
        return obj.updated_at
