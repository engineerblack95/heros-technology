from django.urls import path
from . import views

app_name = 'products'

urlpatterns = [
    path('', views.home, name='home'),
    path('product/<int:id>/', views.product_detail, name='product_detail'),
    path('about/', views.AboutView.as_view(), name='about'),
    path('search/', views.search, name='search'),
    # REMOVED: All cart-related URLs
]