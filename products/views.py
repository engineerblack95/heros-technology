from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Q
from django.views.generic import TemplateView
from .models import Product, Category, TeamMember
from cart.models import Cart  # Import Cart model
from suppliers.models import SupplierProduct  # Import SupplierProduct model


# =========================================================
# Home / Product Detail Views
# =========================================================

def home(request):
    """Homepage showing only APPROVED products, with search & category filtering."""
    query = request.GET.get('q')
    category_slug = request.GET.get('category')

    # ✅ Only show products that are available
    products = Product.objects.filter(is_available=True)
    
    # ✅ Filter: Only show products that are either:
    # 1. Regular products (not from any supplier)
    # 2. OR supplier products that are APPROVED
    approved_supplier_products = SupplierProduct.objects.filter(
        status='approved'
    ).values_list('product_id', flat=True)
    
    products = products.filter(
        Q(supplier_product__isnull=True) | Q(id__in=approved_supplier_products)
    ).distinct()
    
    categories = Category.objects.all()

    if category_slug:
        products = products.filter(category__slug=category_slug)
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )

    # Add image URL helper to each product
    for product in products:
        product.display_image = product.get_image_url()

    context = {
        'products': products,
        'categories': categories,
        'query': query,
        'selected_category': category_slug,
    }
    return render(request, 'products/home.html', context)


def product_detail(request, id):
    """Product detail page with available stock calculation.
    Only shows product if it's a regular product or approved supplier product.
    """
    product = get_object_or_404(Product, id=id, is_available=True)
    
    # Add display image to product
    product.display_image = product.get_image_url()
    
    # ✅ Check if product is from supplier and needs approval
    try:
        supplier_product = SupplierProduct.objects.get(product=product)
        
        # If it's a supplier product, check if approved
        if supplier_product.status != 'approved':
            messages.error(
                request, 
                "This product is pending approval and not available yet."
            )
            return redirect('products:home')
            
        # If approved, show it normally
    except SupplierProduct.DoesNotExist:
        # Regular product (not from supplier) - show normally
        pass
    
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
    
    # Get related products - only show approved ones
    related_products = product.category.products.filter(
        is_available=True
    ).exclude(id=product.id)
    
    # ✅ Filter related products to only show approved supplier products
    approved_supplier_ids = SupplierProduct.objects.filter(
        status='approved'
    ).values_list('product_id', flat=True)
    
    filtered_related = []
    for p in related_products:
        # Check if it's a supplier product
        try:
            supplier_p = SupplierProduct.objects.get(product=p)
            if supplier_p.status == 'approved':
                p.display_image = p.get_image_url()
                filtered_related.append(p)
        except SupplierProduct.DoesNotExist:
            # Regular product - include
            p.display_image = p.get_image_url()
            filtered_related.append(p)
    
    # Limit to 4 products
    filtered_related = filtered_related[:4]
    
    # ✅ Get supplier info for the product (if it's from a supplier)
    supplier_info = None
    try:
        supplier_product = SupplierProduct.objects.get(product=product)
        if supplier_product.status == 'approved':
            supplier_info = {
                'business_name': supplier_product.supplier.business_name,
                'rating': getattr(supplier_product.supplier, 'rating', None),
                'total_sales': supplier_product.supplier.total_sales,
            }
    except SupplierProduct.DoesNotExist:
        pass

    context = {
        'product': product,
        'available_stock': available_stock,
        'in_cart_qty': cart_item_count,
        'related_products': filtered_related,
        'supplier_info': supplier_info,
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
    """Simple product search page - only shows approved products."""
    query = request.GET.get('q', '')
    
    if query:
        # Base products query
        products = Product.objects.filter(
            Q(name__icontains=query) | Q(description__icontains=query),
            is_available=True
        )
        
        # ✅ Filter: Only show approved supplier products
        approved_supplier_products = SupplierProduct.objects.filter(
            status='approved'
        ).values_list('product_id', flat=True)
        
        products = products.filter(
            Q(supplier_product__isnull=True) | Q(id__in=approved_supplier_products)
        ).distinct()
        
        # Add display image to each product
        for product in products:
            product.display_image = product.get_image_url()
    else:
        products = Product.objects.none()
    
    # Get categories for filter
    categories = Category.objects.all()
    selected_category = request.GET.get('category', '')
    
    if selected_category:
        products = products.filter(category__slug=selected_category)
    
    context = {
        'products': products,
        'query': query,
        'categories': categories,
        'selected_category': selected_category,
        'product_count': products.count(),
    }
    return render(request, 'products/search_results.html', context)


# =========================================================
# Admin Helper - Get Pending Products Count
# =========================================================

def get_pending_products_count():
    """Helper function to get count of pending products (for admin dashboard)"""
    from suppliers.models import SupplierProduct
    return SupplierProduct.objects.filter(status='pending').count()


# =========================================================
# Supplier Products Preview (Admin View)
# =========================================================

def supplier_products_preview(request):
    """Preview of supplier products (for admin/supplier reference)"""
    from suppliers.models import SupplierProduct
    
    # Get all supplier products with related data
    pending_products = SupplierProduct.objects.filter(
        status='pending'
    ).select_related('supplier', 'product', 'supplier__user').order_by('-created_at')
    
    approved_products = SupplierProduct.objects.filter(
        status='approved'
    ).select_related('supplier', 'product').order_by('-approved_at')[:20]
    
    rejected_products = SupplierProduct.objects.filter(
        status='rejected'
    ).select_related('supplier', 'product').order_by('-updated_at')[:20]
    
    # Add display image to each product
    for product in pending_products:
        product.display_image = product.product.get_image_url() if product.product else None
    for product in approved_products:
        product.display_image = product.product.get_image_url() if product.product else None
    for product in rejected_products:
        product.display_image = product.product.get_image_url() if product.product else None
    
    # Calculate statistics
    total_pending = pending_products.count()
    total_approved = approved_products.count()
    total_rejected = rejected_products.count()
    
    context = {
        'pending_products': pending_products,
        'approved_products': approved_products,
        'rejected_products': rejected_products,
        'total_pending': total_pending,
        'total_approved': total_approved,
        'total_rejected': total_rejected,
        'total_products': total_pending + total_approved + total_rejected,
    }
    return render(request, 'products/supplier_products_preview.html', context)


# =========================================================
# Category Products View (Optional)
# =========================================================

def category_products(request, slug):
    """Display products by category with approval filtering"""
    category = get_object_or_404(Category, slug=slug)
    
    # Get approved supplier product IDs
    approved_supplier_ids = SupplierProduct.objects.filter(
        status='approved'
    ).values_list('product_id', flat=True)
    
    # Filter products by category and approval status
    products = Product.objects.filter(
        category=category,
        is_available=True
    ).filter(
        Q(supplier_product__isnull=True) | Q(id__in=approved_supplier_ids)
    ).distinct()
    
    # Add display image to each product
    for product in products:
        product.display_image = product.get_image_url()
    
    context = {
        'category': category,
        'products': products,
        'product_count': products.count(),
    }
    return render(request, 'products/category_products.html', context)