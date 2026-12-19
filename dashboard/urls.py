from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('login/', views.dashboard_login, name='login'),
    path('logout/', views.dashboard_logout, name='logout'),
    path('', views.dashboard_home, name='home'),
    path('products/', views.product_list, name='products'),
    path('materials/add/', views.product_create, name='add_material'),
    path('products/new/', views.product_create, name='product_create'),
    path('products/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('products/export-csv/', views.products_export_csv, name='products_export_csv'),
    path('products/import-csv/', views.products_import_csv, name='products_import_csv'),
    path('categories/', views.category_manage, name='categories'),
    path('orders/', views.order_list, name='orders'),
    path('orders/<str:order_number>/', views.order_detail, name='order_detail'),
    path('inventory/', views.inventory_view, name='inventory'),
    path('customers/', views.customer_list, name='customers'),
    path('customers/<int:pk>/toggle/', views.customer_toggle_active, name='customer_toggle'),
    path('website/', views.website_manage, name='website'),
    path('coupons/<int:pk>/delete/', views.delete_coupon, name='coupon_delete'),
    path('audit-logs/', views.audit_logs_view, name='audit_logs'),
]
