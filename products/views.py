from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Q
from django.views.generic import TemplateView
from .models import Product, Category, TeamMember
from cart.models import Cart  # Import Cart model


# =========================================================
# Home / Product Detail Views
# =========================================================

def home(request):
    """Homepage showing all available products, with search & category filtering."""
    query = request.GET.get('q')
    category_slug = request.GET.get('category')

    products = Product.objects.filter(is_available=True)
    categories = Category.objects.all()

    if category_slug:
        products = products.filter(category__slug=category_slug)
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )

    context = {
        'products': products,
        'categories': categories,
        'query': query,
        'selected_category': category_slug,
    }
    return render(request, 'products/home.html', context)


def product_detail(request, id):
    """Product detail page with available stock calculation."""
    product = get_object_or_404(Product, id=id, is_available=True)
    
    # Calculate available stock considering items already in cart
    cart_item_count = 0
    
    if request.user.is_authenticated:
        # For logged-in users
        try:
            cart = Cart.objects.get(user=request.user)
            cart_item = cart.items.filter(product=product).first()
            if cart_item:
                cart_item_count = cart_item.quantity
        except Cart.DoesNotExist:
            pass
    elif request.session.session_key:
        # For anonymous users with session
        try:
            cart = Cart.objects.get(session_id=request.session.session_key)
            cart_item = cart.items.filter(product=product).first()
            if cart_item:
                cart_item_count = cart_item.quantity
        except Cart.DoesNotExist:
            pass
    
    # Calculate available stock
    available_stock = max(product.stock - cart_item_count, 0)
    
    # Get related products
    related_products = product.category.products.filter(
        is_available=True
    ).exclude(id=product.id)[:4]

    context = {
        'product': product,
        'available_stock': available_stock,
        'in_cart_qty': cart_item_count,
        'related_products': related_products,
    }
    return render(request, 'products/product_detail.html', context)


# =========================================================
# About Us Page
# =========================================================

class AboutView(TemplateView):
    """Displays About Us information and team members."""
    template_name = "about.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["team"] = TeamMember.objects.all().order_by("order")
        return context


# =========================================================
# Search View
# =========================================================

def search(request):
    """Simple product search page."""
    query = request.GET.get('q', '')
    products = Product.objects.filter(name__icontains=query) if query else Product.objects.none()
    return render(request, 'products/search_results.html', {
        'products': products,
        'query': query,
    })