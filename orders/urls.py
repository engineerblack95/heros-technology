from django.urls import path
from . import views
from . import admin_views  # ✅ Add this import

app_name = 'orders'

urlpatterns = [
    # Admin Dashboard - for /admin/orders/dashboard/
    path('', admin_views.admin_dashboard, name='admin_dashboard'),
    
    # Checkout process
    path('checkout/', views.checkout_view, name='checkout'),

    # After successful checkout
    path('confirmation/<int:order_id>/', views.order_confirmation, name='order_confirmation'),

    # Payment success page
    path('payment-success/<int:order_id>/', views.payment_success, name='payment_success'),

    # Order history for logged-in user
    path('history/', views.order_list_view, name='order_history'),

    # My Orders (personalized route)
    path('my-orders/', views.my_orders_view, name='my_orders'),

    # Single order details
    path('<int:order_id>/', views.order_detail_view, name='order_detail'),

    # Order tracking
    path('track/', views.track_order_view, name='track_order'),
]