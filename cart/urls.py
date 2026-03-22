from django.urls import path
from . import views

app_name = 'cart'  # This is required for namespace to work

urlpatterns = [
    path('', views.cart_detail, name='detail'),
    path('add/<int:product_id>/', views.cart_add, name='add'),
    path('update/<int:item_id>/', views.cart_update, name='update'),
    path('remove/<int:item_id>/', views.cart_remove, name='remove'),
    path('clear/', views.cart_clear, name='clear'),
    
    # UPDATED: Replace cart_checkout with these two new views
    path('checkout/', views.checkout_form, name='checkout'),           # Shows the form
    path('process-checkout/', views.process_checkout, name='process_checkout'),  # Processes the form
    
    path('summary/', views.cart_summary, name='summary'),
    path('api/update/', views.cart_update_ajax, name='api_update'),
    path('api/count/', views.cart_count, name='api_count'),
]