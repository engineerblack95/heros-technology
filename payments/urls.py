from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    # Payment method selection
    path('select/<int:order_id>/', views.select_payment_method, name='select_method'),
    
    # Mobile Money
    path('mobile-money/<int:order_id>/', views.mobile_money_payment, name='mobile_money'),
    
    # Card Payment
    path('card/<int:order_id>/', views.card_payment, name='card'),
    
    # Payment processing and verification
    path('processing/<str:tx_ref>/', views.payment_processing, name='payment_processing'),
    path('verify/<str:tx_ref>/', views.verify_payment, name='verify_payment'),
    path('success/<int:order_id>/', views.payment_success, name='payment_success'),
    
    # Webhook and callback
    path('webhook/', views.flutterwave_webhook, name='webhook'),
    path('callback/', views.payment_callback, name='callback'),
]