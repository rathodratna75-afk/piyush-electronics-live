from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('checkout/', views.checkout_view, name='checkout'),
    path('history/', views.order_history, name='history'),
    path('track/', views.track_order, name='track'),
    path('<str:order_number>/confirmation/', views.order_confirmation, name='confirmation'),
    path('<str:order_number>/pay/', views.razorpay_pay_view, name='razorpay_pay'),
    path('<str:order_number>/verify-payment/', views.razorpay_verify_view, name='razorpay_verify'),
    path('<str:order_number>/cancel/', views.cancel_order, name='cancel'),
    path('<str:order_number>/invoice/', views.invoice_view, name='invoice'),
    path('<str:order_number>/', views.order_detail, name='detail'),
]
