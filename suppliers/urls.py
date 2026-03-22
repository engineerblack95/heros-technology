# suppliers/urls.py
from django.urls import path
from . import views

app_name = 'suppliers'

urlpatterns = [
    # Application
    path('apply/', views.apply_for_supplier, name='apply'),
    path('application-status/', views.application_status, name='application_status'),
    
    # Dashboard
    path('dashboard/', views.supplier_dashboard, name='dashboard'),
    
    # Products
    path('products/', views.supplier_products, name='products'),
    path('products/add/', views.add_product, name='add_product'),
    path('products/<int:product_id>/edit/', views.edit_product, name='edit_product'),
    
    # Orders
    path('orders/', views.supplier_orders, name='orders'),
    path('orders/<int:order_id>/', views.order_detail, name='order_detail'),
    path('orders/<int:order_id>/update/', views.update_order_status, name='update_order_status'),
    
    # Withdrawals
    path('withdrawals/', views.withdrawals, name='withdrawals'),
    path('withdrawals/request/', views.withdrawal_request, name='withdrawal_request'),
    
    # Notifications
    path('notifications/<int:notification_id>/read/', views.mark_notification_read, name='mark_notification_read'),
    
    # Analytics
    path('analytics/', views.supplier_analytics, name='analytics'),
]