from django.urls import path
from . import views

app_name = 'api'

urlpatterns = [
    path('products/', views.ProductListAPI.as_view(), name='products'),
    path('products/<slug:slug>/', views.ProductDetailAPI.as_view(), name='product_detail'),
    path('categories/', views.CategoryListAPI.as_view(), name='categories'),
    path('brands/', views.BrandListAPI.as_view(), name='brands'),
    path('my-orders/', views.MyOrdersAPI.as_view(), name='my_orders'),
    path('admin/stats/', views.AdminStatsAPI.as_view(), name='admin_stats'),
]
