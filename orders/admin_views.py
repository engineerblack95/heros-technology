# orders/admin_views.py
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.db.models import Count, Sum, Q
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from .models import Order

# Import supplier models
from suppliers.models import SupplierProfile, SupplierWithdrawal, SupplierProduct, SupplierOrder


@staff_member_required
def admin_dashboard(request):
    """Powerful admin dashboard with comprehensive search and filtering"""
    
    # ========== GET SEARCH PARAMETERS ==========
    search_query = request.GET.get('search', '')
    order_status = request.GET.get('order_status', '')
    payment_status = request.GET.get('payment_status', '')
    supplier_status = request.GET.get('supplier_status', '')
    product_status = request.GET.get('product_status', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    user_type = request.GET.get('user_type', '')  # 'supplier' or 'customer'
    
    # ========== DATE RANGE ==========
    today = timezone.now().date()
    
    # ========== ORDER STATISTICS ==========
    # Base order queryset
    order_qs = Order.objects.all()
    
    # Apply order filters
    if search_query:
        order_qs = order_qs.filter(
            Q(id__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(user__email__icontains=search_query) |
            Q(full_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(tracking_number__icontains=search_query) |
            Q(payment_reference__icontains=search_query)
        )
    
    if order_status:
        order_qs = order_qs.filter(status=order_status)
    
    if payment_status:
        order_qs = order_qs.filter(payment_status=payment_status)
    
    if date_from:
        order_qs = order_qs.filter(created_at__date__gte=date_from)
    
    if date_to:
        order_qs = order_qs.filter(created_at__date__lte=date_to)
    
    # Statistics
    total_orders = order_qs.count()
    total_revenue = order_qs.filter(payment_status='paid').aggregate(total=Sum('total'))['total'] or Decimal('0.00')
    pending_orders = order_qs.filter(Q(payment_status='pending') | Q(payment_status='processing')).count()
    paid_orders = order_qs.filter(payment_status='paid').count()
    recent_orders = order_qs.select_related('user').order_by('-created_at')[:10]
    
    # Orders by status
    orders_by_status = order_qs.values('status').annotate(count=Count('status')).order_by('-count')
    orders_by_payment = order_qs.values('payment_method').annotate(count=Count('payment_method')).exclude(payment_method__isnull=True)
    
    # Daily sales
    daily_sales = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_total = order_qs.filter(
            created_at__date=day,
            payment_status='paid'
        ).aggregate(total=Sum('total'))['total'] or Decimal('0.00')
        daily_sales.append({
            'date': day.strftime('%Y-%m-%d'),
            'total': float(day_total)
        })
    
    # ========== CUSTOMER STATISTICS ==========
    # Get all users
    all_users = User.objects.all()
    
    # Apply search to users
    user_qs = all_users
    if search_query:
        user_qs = user_qs.filter(
            Q(username__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query)
        )
    
    # Filter by user type
    if user_type == 'supplier':
        user_qs = user_qs.filter(supplier_profile__isnull=False)
    elif user_type == 'customer':
        user_qs = user_qs.filter(supplier_profile__isnull=True)
    
    total_users = user_qs.count()
    regular_customers = all_users.filter(supplier_profile__isnull=True).count()
    
    # Top customers (by order total)
    top_customers = Order.objects.filter(
        payment_status='paid',
        user__isnull=False
    ).values(
        'user__id', 'user__username', 'user__email', 'user__first_name', 'user__last_name'
    ).annotate(
        total_spent=Sum('total'),
        order_count=Count('id')
    ).order_by('-total_spent')[:10]
    
    for customer in top_customers:
        if customer['user__first_name'] and customer['user__last_name']:
            customer['display_name'] = f"{customer['user__first_name']} {customer['user__last_name']}"
        elif customer['user__first_name']:
            customer['display_name'] = customer['user__first_name']
        else:
            customer['display_name'] = customer['user__username']
    
    # ========== SUPPLIER STATISTICS ==========
    supplier_qs = SupplierProfile.objects.all()
    
    if search_query:
        supplier_qs = supplier_qs.filter(
            Q(business_name__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(user__email__icontains=search_query) |
            Q(phone__icontains=search_query) |
            Q(address__icontains=search_query)
        )
    
    if supplier_status:
        supplier_qs = supplier_qs.filter(status=supplier_status)
    
    total_suppliers = supplier_qs.count()
    pending_suppliers = supplier_qs.filter(status='pending').count()
    approved_suppliers = supplier_qs.filter(status='approved').count()
    suspended_suppliers = supplier_qs.filter(status='suspended').count()
    rejected_suppliers = supplier_qs.filter(status='rejected').count()
    
    # Total earnings from all suppliers
    total_supplier_earnings = supplier_qs.aggregate(total=Sum('total_earned'))['total'] or Decimal('0.00')
    total_supplier_balance = supplier_qs.aggregate(total=Sum('balance'))['total'] or Decimal('0.00')
    
    # ========== PRODUCT STATISTICS ==========
    product_qs = SupplierProduct.objects.all()
    
    if search_query:
        product_qs = product_qs.filter(
            Q(product__name__icontains=search_query) |
            Q(supplier__business_name__icontains=search_query) |
            Q(product__category__name__icontains=search_query) |
            Q(product__description__icontains=search_query)
        )
    
    if product_status:
        product_qs = product_qs.filter(status=product_status)
    
    total_supplier_products = product_qs.count()
    pending_products = product_qs.filter(status='pending').count()
    approved_products = product_qs.filter(status='approved').count()
    rejected_products = product_qs.filter(status='rejected').count()
    
    # ========== PENDING PRODUCTS LIST ==========
    pending_products_list = product_qs.filter(
        status='pending'
    ).select_related('supplier', 'product', 'supplier__user').order_by('-created_at')[:15]
    
    # ========== RECENT APPROVED PRODUCTS ==========
    recent_approved_products = product_qs.filter(
        status='approved'
    ).select_related('supplier', 'product').order_by('-approved_at')[:10]
    
    # ========== RECENT REJECTED PRODUCTS WITH REASONS ==========
    recent_rejected_products = product_qs.filter(
        status='rejected'
    ).exclude(rejection_reason__isnull=True).select_related('supplier', 'product').order_by('-updated_at')[:10]
    
    # ========== PENDING SUPPLIERS LIST ==========
    pending_suppliers_list = supplier_qs.filter(status='pending').order_by('-created_at')
    
    # ========== ALL SUPPLIERS LIST ==========
    all_suppliers_list = supplier_qs.select_related('user').order_by('-created_at')
    
    # ========== PENDING WITHDRAWALS ==========
    pending_withdrawals = SupplierWithdrawal.objects.filter(
        status='pending'
    ).select_related('supplier', 'supplier__user').order_by('-request_date')[:10]
    
    # ========== RECENT SUPPLIER ORDERS ==========
    recent_supplier_orders = SupplierOrder.objects.select_related(
        'supplier', 'order'
    ).order_by('-created_at')[:10]
    
    # ========== SUPPLIER PERFORMANCE (Top Suppliers by Sales) ==========
    top_suppliers = supplier_qs.filter(
        status='approved'
    ).annotate(
        total_sales_value=Sum('orders__supplier_earnings'),
        total_orders_count=Count('orders')
    ).order_by('-total_sales_value')[:5]
    
    # ========== PRODUCT APPROVAL STATS BY SUPPLIER ==========
    product_approval_stats = supplier_qs.filter(
        status='approved'
    ).annotate(
        total_products=Count('products'),
        approved_count=Count('products', filter=Q(products__status='approved')),
        pending_count=Count('products', filter=Q(products__status='pending')),
        rejected_count=Count('products', filter=Q(products__status='rejected'))
    ).order_by('-total_products')[:10]
    
    # ========== REGULAR CUSTOMERS LIST (Non-suppliers) - FIXED ==========
    # ✅ Build queryset first, apply filters, THEN slice
    regular_customers_qs = all_users.filter(
        supplier_profile__isnull=True
    ).order_by('-date_joined')
    
    if search_query:
        regular_customers_qs = regular_customers_qs.filter(
            Q(username__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query)
        )
    
    # ✅ Apply slice AFTER all filters
    regular_customers_list = regular_customers_qs[:20]
    
    # ========== CUSTOMER ORDER STATISTICS - FIXED ==========
    # ✅ Use the filtered queryset (not the sliced one) for stats
    customer_order_stats = []
    for user in regular_customers_qs[:10]:  # Use regular_customers_qs, not regular_customers_list
        order_count = Order.objects.filter(user=user).count()
        total_spent = Order.objects.filter(user=user, payment_status='paid').aggregate(total=Sum('total'))['total'] or Decimal('0.00')
        customer_order_stats.append({
            'user': user,
            'order_count': order_count,
            'total_spent': total_spent
        })
    
    context = {
        # Search parameters
        'search_query': search_query,
        'order_status': order_status,
        'payment_status': payment_status,
        'supplier_status': supplier_status,
        'product_status': product_status,
        'date_from': date_from,
        'date_to': date_to,
        'user_type': user_type,
        
        # Status choices for filters
        'order_status_choices': Order.STATUS_CHOICES,
        'payment_status_choices': Order.PAYMENT_STATUS_CHOICES,
        'supplier_status_choices': SupplierProfile.STATUS_CHOICES,
        'product_status_choices': SupplierProduct.STATUS_CHOICES,
        
        # Order stats
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'pending_orders': pending_orders,
        'paid_orders': paid_orders,
        'recent_orders': recent_orders,
        'orders_by_status': orders_by_status,
        'orders_by_payment': orders_by_payment,
        'daily_sales': daily_sales,
        
        # Customer stats
        'total_users': total_users,
        'regular_customers': regular_customers,
        'regular_customers_list': regular_customers_list,
        'customer_order_stats': customer_order_stats,
        'top_customers': top_customers,
        
        # Supplier stats
        'total_suppliers': total_suppliers,
        'pending_suppliers': pending_suppliers,
        'approved_suppliers': approved_suppliers,
        'suspended_suppliers': suspended_suppliers,
        'rejected_suppliers': rejected_suppliers,
        'total_supplier_earnings': total_supplier_earnings,
        'total_supplier_balance': total_supplier_balance,
        'pending_suppliers_count': pending_suppliers,
        
        # Product stats
        'total_supplier_products': total_supplier_products,
        'pending_products': pending_products,
        'approved_products': approved_products,
        'rejected_products': rejected_products,
        'pending_products_count': pending_products,
        
        # Lists
        'pending_products_list': pending_products_list,
        'recent_approved_products': recent_approved_products,
        'recent_rejected_products': recent_rejected_products,
        'product_approval_stats': product_approval_stats,
        'pending_suppliers_list': pending_suppliers_list,
        'all_suppliers': all_suppliers_list,
        'pending_withdrawals': pending_withdrawals,
        'recent_supplier_orders': recent_supplier_orders,
        'top_suppliers': top_suppliers,
    }
    
    return render(request, 'orders/dashboard/dashboard.html', context)