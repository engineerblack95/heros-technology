# orders/admin.py
from django.contrib import admin, messages
from django.utils.html import format_html
from django.urls import path
from django.template.response import TemplateResponse
from django.db.models import Count, Sum, Q
from django.utils import timezone
from datetime import timedelta
from django.db import connection
from django.shortcuts import redirect
from .models import Order, OrderItem
from .utils.email_utils import OrderEmailSender


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    readonly_fields = ('product_name', 'unit_price', 'quantity', 'line_total')
    extra = 0
    can_delete = False
    fields = ('product_name', 'quantity', 'unit_price', 'line_total')


class PaymentStatusFilter(admin.SimpleListFilter):
    """Custom filter for payment status"""
    title = 'payment status'
    parameter_name = 'payment_status'
    
    def lookups(self, request, model_admin):
        return [
            ('pending', 'Pending'),
            ('processing', 'Processing'),
            ('paid', 'Paid'),
            ('failed', 'Failed'),
            ('refunded', 'Refunded'),
        ]
    
    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(payment_status=self.value())


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    # --- List Display ---
    list_display = (
        'id',
        'get_user_display',
        'colored_status',
        'colored_payment_status',
        'total',
        'payment_method',
        'tracking_number',
        'created_at',
        'order_actions',
    )
    
    list_display_links = ('id', 'get_user_display')
    
    # --- Filters ---
    list_filter = (
        'status',
        PaymentStatusFilter,
        'payment_method',
        'created_at',
    )
    
    # --- Search Fields ---
    search_fields = (
        'id',
        'user__username',
        'user__email',
        'full_name',
        'email',
        'phone',
        'tracking_number',
        'payment_reference',
        'transaction_id',
        'flutterwave_tx_ref',
    )
    
    # --- Date Hierarchy ---
    date_hierarchy = 'created_at'
    
    # --- Inlines ---
    inlines = [OrderItemInline]
    
    # --- Readonly Fields ---
    readonly_fields = (
        'created_at',
        'total',
        'tracking_number',
        'transaction_id',
        'flutterwave_tx_ref',
        'payment_date',
        'formatted_payment_response',
    )
    
    # --- Ordering ---
    ordering = ['-created_at']
    
    # --- Fieldsets for Better Organization ---
    fieldsets = (
        ('Order Information', {
            'fields': (
                'user',
                'status',
                'total',
                'note',
                'created_at',
            ),
            'classes': ('wide',)
        }),
        
        ('Payment Details', {
            'fields': (
                'payment_method',
                'payment_status',
                'payment_reference',
                'transaction_id',
                'flutterwave_tx_ref',
                'payment_date',
                'formatted_payment_response',
            ),
            'classes': ('wide',)
        }),
        
        ('Customer Information', {
            'fields': (
                'full_name',
                'email',
                'phone',
                'shipping_address',
            ),
            'classes': ('wide',)
        }),
        
        ('Shipping Information', {
            'fields': (
                'tracking_number',
            ),
            'classes': ('wide',)
        }),
    )
    
    # --- Custom Actions ---
    actions = [
        'force_delete_orders',  # ✅ FORCE DELETE ACTION
        'mark_as_processing',
        'mark_as_shipped',
        'mark_as_delivered',
        'mark_as_cancelled',
        'mark_payment_as_paid',
        'mark_payment_as_failed',
        'send_payment_confirmation',
        'send_status_email',
        'export_orders_csv',
    ]

    # ========================
    # Custom Display Methods
    # ========================
    
    def get_user_display(self, obj):
        """Handle deleted users gracefully"""
        if obj.user:
            return obj.user.username
        return "Deleted User"
    get_user_display.short_description = "User"
    
    @admin.display(description="Order Status")
    def colored_status(self, obj):
        """Show colored badge for order status."""
        color_map = {
            'pending': '#FFA500',      # Orange
            'paid': '#28A745',          # Green
            'processing': '#007BFF',    # Blue
            'shipped': '#17A2B8',       # Cyan
            'delivered': '#28A745',     # Green
            'cancelled': '#DC3545',     # Red
        }
        color = color_map.get(obj.status, '#6C757D')  # Default gray
        return format_html(
            '<span style="color: white; background: {}; padding: 3px 8px; border-radius: 5px; font-weight: 500;">{}</span>',
            color,
            obj.get_status_display(),
        )

    @admin.display(description="Payment Status")
    def colored_payment_status(self, obj):
        """Show colored badge for payment status."""
        color_map = {
            'pending': '#FFA500',      # Orange
            'processing': '#007BFF',   # Blue
            'paid': '#28A745',         # Green
            'failed': '#DC3545',       # Red
            'refunded': '#6C757D',     # Gray
        }
        color = color_map.get(obj.payment_status, '#6C757D')
        return format_html(
            '<span style="color: white; background: {}; padding: 3px 8px; border-radius: 5px; font-weight: 500;">{}</span>',
            color,
            obj.get_payment_status_display(),
        )

    @admin.display(description="Actions")
    def order_actions(self, obj):
        """Quick action buttons"""
        return format_html(
            '<a class="button" href="/admin/orders/order/{}/change/" style="background: #007bff; color: white; padding: 3px 8px; border-radius: 3px; text-decoration: none; margin-right: 5px; font-size: 12px;">✏️ Edit</a>'
            '<a class="button" href="/orders/{}/" target="_blank" style="background: #28a745; color: white; padding: 3px 8px; border-radius: 3px; text-decoration: none; margin-right: 5px; font-size: 12px;">👁️ View</a>'
            '<a class="button" href="#" onclick="forceDeleteOrder({}); return false;" style="background: #dc3545; color: white; padding: 3px 8px; border-radius: 3px; text-decoration: none; font-size: 12px;">🗑️ Delete</a>',
            obj.id, obj.id, obj.id
        )

    def formatted_payment_response(self, obj):
        """Pretty print payment response JSON"""
        if obj.payment_response:
            import json
            try:
                # If it's a string, parse it first
                if isinstance(obj.payment_response, str):
                    data = json.loads(obj.payment_response)
                else:
                    data = obj.payment_response
                formatted = json.dumps(data, indent=2)
                return format_html(
                    '<pre style="background: #f8f9fa; padding: 10px; border-radius: 5px; max-height: 300px; overflow: auto;">{}</pre>',
                    formatted
                )
            except:
                return str(obj.payment_response)
        return 'No payment response data'
    formatted_payment_response.short_description = 'Payment Response'

    # ========================
    # FORCE DELETE ACTION
    # ========================
    
    def force_delete_orders(self, request, queryset):
        """Force delete orders and all related objects without permission checks"""
        deleted_count = 0
        failed_count = 0
        failed_orders = []
        
        for order in queryset:
            try:
                # Delete order items first using raw SQL to bypass permissions
                with connection.cursor() as cursor:
                    cursor.execute("DELETE FROM orders_orderitem WHERE order_id = %s", [order.id])
                # Then delete the order
                order.delete()
                deleted_count += 1
            except Exception as e:
                failed_count += 1
                failed_orders.append(f"#{order.id}")
                self.message_user(
                    request, 
                    f"❌ Error deleting order #{order.id}: {str(e)}", 
                    messages.ERROR
                )
        
        if deleted_count > 0:
            self.message_user(
                request, 
                f"✅ Successfully force deleted {deleted_count} order(s).", 
                messages.SUCCESS
            )
        if failed_count > 0:
            self.message_user(
                request, 
                f"⚠️ Failed to delete {failed_count} order(s): {', '.join(failed_orders)}", 
                messages.WARNING
            )
    
    force_delete_orders.short_description = "🗑️ Force delete selected orders (bypass permissions)"

    # ========================
    # Bulk Actions
    # ========================
    
    def mark_as_processing(self, request, queryset):
        updated = queryset.update(status=Order.STATUS_PROCESSING)
        self.message_user(request, f"✅ {updated} order(s) marked as Processing.", messages.SUCCESS)
    mark_as_processing.short_description = "Mark selected orders as Processing"

    def mark_as_shipped(self, request, queryset):
        # Generate tracking numbers if missing
        for order in queryset:
            if not order.tracking_number:
                order.save()  # This will generate tracking number
        updated = queryset.update(status=Order.STATUS_SHIPPED)
        self.message_user(request, f"✅ {updated} order(s) marked as Shipped.", messages.SUCCESS)
    mark_as_shipped.short_description = "Mark selected orders as Shipped"

    def mark_as_delivered(self, request, queryset):
        updated = queryset.update(status=Order.STATUS_DELIVERED)
        self.message_user(request, f"✅ {updated} order(s) marked as Delivered.", messages.SUCCESS)
    mark_as_delivered.short_description = "Mark selected orders as Delivered"

    def mark_as_cancelled(self, request, queryset):
        updated = queryset.update(status=Order.STATUS_CANCELLED)
        self.message_user(request, f"✅ {updated} order(s) marked as Cancelled.", messages.WARNING)
    mark_as_cancelled.short_description = "Cancel selected orders"

    def mark_payment_as_paid(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(
            payment_status='paid',
            payment_date=timezone.now(),
            status=Order.STATUS_PAID
        )
        self.message_user(request, f"✅ {updated} order(s) marked as Paid.", messages.SUCCESS)
    mark_payment_as_paid.short_description = "Mark payment as Paid"

    def mark_payment_as_failed(self, request, queryset):
        updated = queryset.update(payment_status='failed')
        self.message_user(request, f"⚠️ {updated} order(s) marked as Failed.", messages.WARNING)
    mark_payment_as_failed.short_description = "Mark payment as Failed"

    def send_payment_confirmation(self, request, queryset):
        """Send payment confirmation emails"""
        sent = 0
        for order in queryset:
            if order.payment_status == 'paid':
                if OrderEmailSender.send_payment_confirmation(order):
                    sent += 1
            else:
                self.message_user(
                    request, 
                    f"Order #{order.id} is not paid yet. Skipped.", 
                    messages.WARNING
                )
        self.message_user(request, f"📧 Sent payment confirmation to {sent} customer(s).", messages.SUCCESS)
    send_payment_confirmation.short_description = "Send payment confirmation emails"

    def send_status_email(self, request, queryset):
        """Send status update emails"""
        sent = 0
        for order in queryset:
            if OrderEmailSender.send_order_status_update(order):
                sent += 1
        self.message_user(request, f"📧 Sent status update to {sent} customer(s).", messages.SUCCESS)
    send_status_email.short_description = "Send status update emails"

    def export_orders_csv(self, request, queryset):
        """Export selected orders to CSV"""
        import csv
        from django.http import HttpResponse
        from datetime import datetime

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="orders_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'Order ID', 'Customer', 'Email', 'Total', 'Status', 
            'Payment Status', 'Payment Method', 'Date', 'Tracking Number'
        ])

        for order in queryset:
            writer.writerow([
                order.id,
                order.full_name or (order.user.username if order.user else 'Deleted User'),
                order.email or (order.user.email if order.user else 'N/A'),
                order.total,
                order.get_status_display(),
                order.get_payment_status_display(),
                order.get_payment_method_display() if order.payment_method else 'N/A',
                order.created_at.strftime('%Y-%m-%d %H:%M'),
                order.tracking_number or 'N/A'
            ])

        self.message_user(request, f"📊 Exported {queryset.count()} orders to CSV.", messages.SUCCESS)
        return response
    export_orders_csv.short_description = "Export selected orders to CSV"

    # ========================
    # Override Delete View
    # ========================
    
    def delete_view(self, request, object_id, extra_context=None):
        """Override delete view to force delete individual orders"""
        try:
            # Get the order
            order = self.get_object(request, object_id)
            
            if order:
                # Delete order items first
                with connection.cursor() as cursor:
                    cursor.execute("DELETE FROM orders_orderitem WHERE order_id = %s", [object_id])
                
                # Delete the order
                order.delete()
                
                self.message_user(request, f"✅ Order #{object_id} deleted successfully!", messages.SUCCESS)
                return redirect('admin:orders_order_changelist')
            else:
                return super().delete_view(request, object_id, extra_context)
        except Exception as e:
            self.message_user(request, f"❌ Error deleting order: {e}", messages.ERROR)
            return super().delete_view(request, object_id, extra_context)

    # ========================
    # Override Methods
    # ========================
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related('user')

    def save_model(self, request, obj, form, change):
        """Send email notifications on status change"""
        if change:
            # Get original status before save
            original = Order.objects.get(pk=obj.pk)
            
            # Save the object first
            super().save_model(request, obj, form, change)
            
            # Check if status changed
            if original.status != obj.status:
                OrderEmailSender.send_order_status_update(obj)
                self.message_user(
                    request,
                    f"📧 Status update email sent for Order #{obj.id}",
                    messages.SUCCESS
                )
            
            # Check if payment status changed to paid
            if original.payment_status != 'paid' and obj.payment_status == 'paid':
                OrderEmailSender.send_payment_confirmation(obj)
                self.message_user(
                    request,
                    f"📧 Payment confirmation email sent for Order #{obj.id}",
                    messages.SUCCESS
                )
        else:
            # New order
            super().save_model(request, obj, form, change)
            OrderEmailSender.send_order_confirmation(obj)
            self.message_user(
                request,
                f"📧 Order confirmation email sent for Order #{obj.id}",
                messages.SUCCESS
            )

    class Media:
        css = {
            'all': ('https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css',)
        }


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product_name', 'quantity', 'unit_price', 'line_total']
    list_filter = ['order__status']
    search_fields = ['order__id', 'product_name']
    readonly_fields = ['product_name', 'unit_price', 'quantity', 'line_total']
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False