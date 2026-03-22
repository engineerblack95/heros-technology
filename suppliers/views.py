# suppliers/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.core.paginator import Paginator
from django.utils import timezone
from django.http import JsonResponse
from .models import (
    SupplierProfile, SupplierProduct, SupplierOrder, 
    SupplierWithdrawal, SupplierNotification
)
from .forms import (
    SupplierApplicationForm, SupplierProductForm, WithdrawalRequestForm
)
from products.models import Product, Category


def check_supplier_access(view_func):
    """Decorator to check if user has approved supplier profile"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:otp_request')
        
        if not hasattr(request.user, 'supplier_profile'):
            messages.error(request, "You need to become a supplier first. Please apply to become a supplier.")
            return redirect('suppliers:apply')
        
        if request.user.supplier_profile.status != 'approved':
            messages.warning(request, f"Your supplier account is {request.user.supplier_profile.get_status_display()}. Please wait for approval.")
            return redirect('suppliers:application_status')
        
        return view_func(request, *args, **kwargs)
    return wrapper


@login_required
def apply_for_supplier(request):
    """Apply to become a supplier"""
    
    # Check if already has a supplier profile
    if hasattr(request.user, 'supplier_profile'):
        if request.user.supplier_profile.status == 'approved':
            messages.info(request, "You are already an approved supplier.")
            return redirect('suppliers:dashboard')
        else:
            return redirect('suppliers:application_status')
    
    if request.method == 'POST':
        form = SupplierApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            supplier = form.save(commit=False)
            supplier.user = request.user
            supplier.status = 'pending'
            supplier.save()
            
            # Create notification
            SupplierNotification.objects.create(
                supplier=supplier,
                title="Application Submitted",
                message="Your supplier application has been submitted successfully. We'll review it within 2-3 business days.",
                link="/suppliers/application-status/"
            )
            
            messages.success(
                request, 
                "Your application has been submitted successfully! We'll review it shortly."
            )
            return redirect('suppliers:application_status')
    else:
        form = SupplierApplicationForm()
    
    return render(request, 'suppliers/apply.html', {'form': form})


@login_required
def application_status(request):
    """Check supplier application status"""
    
    if not hasattr(request.user, 'supplier_profile'):
        messages.info(request, "You haven't applied to become a supplier yet.")
        return redirect('suppliers:apply')
    
    supplier = request.user.supplier_profile
    
    context = {
        'supplier': supplier,
    }
    return render(request, 'suppliers/application_status.html', context)


@login_required
@check_supplier_access
def supplier_dashboard(request):
    """Supplier dashboard"""
    
    supplier = request.user.supplier_profile
    
    # ✅ FIX: Get the full queryset first
    all_products = supplier.products.all()
    
    # Calculate stats using the full queryset
    total_products = all_products.count()
    active_products = all_products.filter(status='approved').count()
    pending_products = all_products.filter(status='pending').count()
    
    # Then take slice for display
    products = all_products[:10]
    recent_orders = supplier.orders.all()[:5]
    notifications = supplier.notifications.filter(is_read=False)[:5]
    
    context = {
        'supplier': supplier,
        'products': products,
        'recent_orders': recent_orders,
        'notifications': notifications,
        'total_products': total_products,
        'active_products': active_products,
        'pending_products': pending_products,
        'total_earned': supplier.total_earned,
        'balance': supplier.balance,
    }
    return render(request, 'suppliers/dashboard.html', context)


@login_required
@check_supplier_access
def supplier_products(request):
    """List all supplier products"""
    
    supplier = request.user.supplier_profile
    all_products = supplier.products.all()
    
    # Pagination
    paginator = Paginator(all_products, 20)
    page = request.GET.get('page')
    products_page = paginator.get_page(page)
    
    context = {
        'products': products_page,
        'total_products': all_products.count(),
    }
    return render(request, 'suppliers/products.html', context)


@login_required
@check_supplier_access
def add_product(request):
    """Add product to supplier's inventory"""
    
    supplier = request.user.supplier_profile
    
    if request.method == 'POST':
        form = SupplierProductForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                with transaction.atomic():
                    # Create product
                    product = Product.objects.create(
                        category=form.cleaned_data['category'],
                        name=form.cleaned_data['name'],
                        description=form.cleaned_data['description'],
                        price=form.cleaned_data['price'],
                        stock=form.cleaned_data['stock'],
                        image_url=form.cleaned_data.get('image_url'),
                        created_by=request.user,
                        is_available=False,
                    )
                    
                    # Link to supplier
                    supplier_product = SupplierProduct.objects.create(
                        supplier=supplier,
                        product=product,
                        base_price=form.cleaned_data['price'],
                        stock_quantity=form.cleaned_data['stock'],
                        status='pending'
                    )
                    
                    # Create notification
                    SupplierNotification.objects.create(
                        supplier=supplier,
                        title="Product Submitted",
                        message=f"Your product '{product.name}' has been submitted for approval.",
                        link=f"/suppliers/products/{supplier_product.id}/"
                    )
                    
                    messages.success(
                        request, 
                        f"Product '{product.name}' has been submitted for approval. We'll review it shortly."
                    )
                    return redirect('suppliers:products')
                    
            except Exception as e:
                messages.error(request, f"Error adding product: {str(e)}")
    else:
        form = SupplierProductForm()
    
    return render(request, 'suppliers/add_product.html', {'form': form})


@login_required
@check_supplier_access
def edit_product(request, product_id):
    """Edit supplier product"""
    
    supplier = request.user.supplier_profile
    supplier_product = get_object_or_404(SupplierProduct, id=product_id, supplier=supplier)
    
    if request.method == 'POST':
        form = SupplierProductForm(request.POST, request.FILES)
        if form.is_valid():
            # Update product
            product = supplier_product.product
            product.category = form.cleaned_data['category']
            product.name = form.cleaned_data['name']
            product.description = form.cleaned_data['description']
            product.price = form.cleaned_data['price']
            product.stock = form.cleaned_data['stock']
            product.image_url = form.cleaned_data.get('image_url')
            product.save()
            
            # Update supplier product
            supplier_product.base_price = form.cleaned_data['price']
            supplier_product.stock_quantity = form.cleaned_data['stock']
            supplier_product.status = 'pending'  # Needs re-approval
            supplier_product.save()
            
            messages.success(request, "Product updated successfully and submitted for re-approval.")
            return redirect('suppliers:products')
    else:
        # Pre-populate form with existing data
        initial_data = {
            'category': supplier_product.product.category,
            'name': supplier_product.product.name,
            'description': supplier_product.product.description,
            'image_url': supplier_product.product.image_url,
            'price': supplier_product.base_price,
            'stock': supplier_product.stock_quantity,
        }
        form = SupplierProductForm(initial=initial_data)
    
    return render(request, 'suppliers/edit_product.html', {'form': form, 'product': supplier_product})


@login_required
@check_supplier_access
def supplier_orders(request):
    """List supplier orders"""
    
    supplier = request.user.supplier_profile
    all_orders = supplier.orders.all()
    
    # Pagination
    paginator = Paginator(all_orders, 20)
    page = request.GET.get('page')
    orders_page = paginator.get_page(page)
    
    context = {
        'orders': orders_page,
    }
    return render(request, 'suppliers/orders.html', context)


@login_required
@check_supplier_access
def order_detail(request, order_id):
    """View order details"""
    
    supplier = request.user.supplier_profile
    supplier_order = get_object_or_404(SupplierOrder, id=order_id, supplier=supplier)
    
    context = {
        'order': supplier_order,
    }
    return render(request, 'suppliers/order_detail.html', context)


@login_required
@check_supplier_access
def update_order_status(request, order_id):
    """Update order status (ship/deliver)"""
    
    if request.method != 'POST':
        return redirect('suppliers:orders')
    
    supplier = request.user.supplier_profile
    supplier_order = get_object_or_404(SupplierOrder, id=order_id, supplier=supplier)
    
    action = request.POST.get('action')
    
    if action == 'process':
        supplier_order.status = 'processing'
        supplier_order.save()
        messages.success(request, f"Order #{supplier_order.order.id} marked as processing.")
    elif action == 'ship':
        supplier_order.status = 'shipped'
        supplier_order.save()
        messages.success(request, f"Order #{supplier_order.order.id} marked as shipped.")
    elif action == 'deliver':
        supplier_order.status = 'delivered'
        supplier_order.save()
        # Add earnings to supplier balance
        supplier_order.supplier.add_earnings(supplier_order.supplier_earnings)
        messages.success(request, f"Order #{supplier_order.order.id} marked as delivered. ${supplier_order.supplier_earnings} added to your balance.")
    
    return redirect('suppliers:order_detail', order_id=supplier_order.id)


@login_required
@check_supplier_access
def withdrawal_request(request):
    """Request withdrawal of earnings"""
    
    supplier = request.user.supplier_profile
    
    if request.method == 'POST':
        form = WithdrawalRequestForm(request.POST)
        if form.is_valid():
            withdrawal = form.save(commit=False)
            withdrawal.supplier = supplier
            withdrawal.save()
            
            messages.success(
                request,
                f"Withdrawal request of ${withdrawal.amount} submitted successfully. We'll process it within 3-5 business days."
            )
            return redirect('suppliers:withdrawals')
    else:
        form = WithdrawalRequestForm()
    
    context = {
        'form': form,
        'balance': supplier.balance,
        'min_withdrawal': 10.00,
    }
    return render(request, 'suppliers/withdrawal_request.html', context)


@login_required
@check_supplier_access
def withdrawals(request):
    """List withdrawal history"""
    
    supplier = request.user.supplier_profile
    all_withdrawals = supplier.withdrawals.all()
    
    context = {
        'withdrawals': all_withdrawals,
    }
    return render(request, 'suppliers/withdrawals.html', context)


@login_required
@check_supplier_access
def mark_notification_read(request, notification_id):
    """Mark notification as read"""
    
    if request.method == 'POST':
        notification = get_object_or_404(
            SupplierNotification, 
            id=notification_id, 
            supplier=request.user.supplier_profile
        )
        notification.mark_as_read()
        return JsonResponse({'status': 'success'})
    
    return JsonResponse({'status': 'error'}, status=400)


@login_required
@check_supplier_access
def supplier_analytics(request):
    """Supplier analytics and reports"""
    
    supplier = request.user.supplier_profile
    
    # Get monthly sales data
    from django.db.models import Sum
    from datetime import timedelta
    
    monthly_sales = []
    for i in range(6):
        month_start = timezone.now() - timedelta(days=30 * i)
        month_end = month_start + timedelta(days=30)
        total = supplier.orders.filter(
            created_at__gte=month_start,
            created_at__lt=month_end,
            status='delivered'
        ).aggregate(total=Sum('supplier_earnings'))['total'] or 0
        monthly_sales.append({
            'month': month_start.strftime('%b %Y'),
            'total': float(total)
        })
    
    context = {
        'supplier': supplier,
        'monthly_sales': monthly_sales,
    }
    return render(request, 'suppliers/analytics.html', context)