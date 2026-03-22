from django.contrib import admin
from django.urls import path, include
from django.conf import settings                 
from django.conf.urls.static import static        
from django.views.generic import TemplateView  


urlpatterns = [
    # ✅ IMPORTANT: Custom admin URLs must come BEFORE the admin.site.urls
    path('admin/orders/dashboard/', include('orders.urls')),
    
    # ⬇️ This must come AFTER custom admin URLs
    path('admin/', admin.site.urls),

    # Accounts
    path('accounts/', include(('accounts.urls', 'accounts'), namespace='accounts')),

    # Products = homepage + product pages
    path('', include(('products.urls', 'products'), namespace='products')),

    # Orders
    path('orders/', include(('orders.urls', 'orders'), namespace='orders')),
    
    # Cart
    path('cart/', include(('cart.urls', 'cart'), namespace='cart')),
    
    path('about/', TemplateView.as_view(template_name="about.html"), name="about"),
    path('', include(('pages.urls', 'pages'), namespace='pages')),
    
    # Payments
    path('payments/', include('payments.urls')),
     path('suppliers/', include('suppliers.urls')),
]

# ✅ Serve media files in development (DEBUG=True)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)