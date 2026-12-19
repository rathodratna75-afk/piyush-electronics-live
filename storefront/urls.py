from django.urls import path
from . import views

app_name = 'storefront'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
    path('newsletter/subscribe/', views.newsletter_subscribe, name='newsletter_subscribe'),
    path('faq/', views.faq, name='faq'),
    path('policy/<slug:page>/', views.policy_page, name='policy'),
    path('robots.txt', views.robots_txt, name='robots_txt'),
]
