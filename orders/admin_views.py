# orders/admin_views.py
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.db.models import Count, Sum, Q
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
from .models import Order

@staff_member_required
def admin_dashboard(request):
    """Custom admin dashboard with analytics"""
    
    # Date ranges
    today = timezone.now().date()
    
    # ========== STATISTICS ==========
    # Total Orders
    total_orders = Order.objects.count()
    
    # Total Revenue (from paid orders only)
    total_revenue = Order.objects.filter(
        payment_status='paid'
    ).aggregate(total=Sum('total'))['total'] or Decimal('0.00')
    
    # Pending Orders (orders with payment pending or processing)
    pending_orders = Order.objects.filter(
        Q(payment_status='pending') | Q(payment_status='processing')
    ).count()
    
    # Paid Orders
    paid_orders = Order.objects.filter(payment_status='paid').count()
    
    # ========== RECENT ORDERS ==========
    recent_orders = Order.objects.select_related('user').order_by('-created_at')[:10]
    
    # ========== ORDERS BY STATUS ==========
    orders_by_status = Order.objects.values('status').annotate(
        count=Count('status')
    ).order_by('-count')
    
    # ========== ORDERS BY PAYMENT METHOD ==========
    orders_by_payment = Order.objects.values('payment_method').annotate(
        count=Count('payment_method')
    ).exclude(payment_method__isnull=True).order_by('-count')
    
    # ========== DAILY SALES (Last 7 Days) ==========
    daily_sales = []
    for i in range(6, -1, -1):  # Go from 6 days ago to today (chronological order)
        day = today - timedelta(days=i)
        day_total = Order.objects.filter(
            created_at__date=day,
            payment_status='paid'
        ).aggregate(total=Sum('total'))['total'] or Decimal('0.00')
        daily_sales.append({
            'date': day.strftime('%Y-%m-%d'),
            'total': float(day_total)
        })
    
    # ========== TOP CUSTOMERS ==========
    top_customers = Order.objects.filter(
        payment_status='paid'
    ).values(
        'user__id',
        'user__username',
        'user__email',
        'user__first_name',
        'user__last_name'
    ).annotate(
        total_spent=Sum('total'),
        order_count=Count('id')
    ).order_by('-total_spent')[:5]
    
    # Format customer names for display
    for customer in top_customers:
        if customer['user__first_name'] and customer['user__last_name']:
            customer['display_name'] = f"{customer['user__first_name']} {customer['user__last_name']}"
        elif customer['user__first_name']:
            customer['display_name'] = customer['user__first_name']
        else:
            customer['display_name'] = customer['user__username']
    
    context = {
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'pending_orders': pending_orders,
        'paid_orders': paid_orders,
        'recent_orders': recent_orders,
        'orders_by_status': orders_by_status,
        'orders_by_payment': orders_by_payment,
        'daily_sales': daily_sales,
        'top_customers': top_customers,
    }
    
    return render(request, 'orders/dashboard/dashboard.html', context)