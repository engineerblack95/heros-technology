# suppliers/admin.py
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils import timezone
from .models import (
    SupplierProfile, SupplierProduct, SupplierOrder, 
    SupplierWithdrawal, SupplierNotification
)


@admin.register(SupplierProfile)
class SupplierProfileAdmin(admin.ModelAdmin):
    list_display = [
        'business_name', 'user', 'status', 'created_at', 
        'total_sales', 'balance', 'admin_actions'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['business_name', 'user__email', 'user__username', 'phone']
    readonly_fields = ['total_sales', 'total_earned', 'balance']
    
    fieldsets = (
        ('Business Information', {
            'fields': ('user', 'business_name', 'business_registration', 'tax_id', 'phone', 'address', 'city', 'country', 'website', 'description')
        }),
        ('Documents', {
            'fields': ('business_license', 'id_document'),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': ('status', 'rejection_reason', 'approved_at')
        }),
        ('Financial', {
            'fields': ('commission_rate', 'total_sales', 'total_earned', 'balance')
        }),
    )
    
    actions = ['approve_suppliers', 'reject_suppliers', 'suspend_suppliers']
    
    def admin_actions(self, obj):
        """Display action buttons for pending suppliers"""
        if obj.status == 'pending':
            return format_html(
                '<a class="button" href="{}" style="background: #28a745; color: white; padding: 3px 8px; border-radius: 3px; margin-right: 5px; text-decoration: none;">✅ Approve</a>'
                '<a class="button" href="{}" style="background: #dc3545; color: white; padding: 3px 8px; border-radius: 3px; text-decoration: none;">❌ Reject</a>',
                f'approve/{obj.id}/',
                f'reject/{obj.id}/'
            )
        elif obj.status == 'approved':
            # ✅ FIXED: Don't use format_html for simple text
            return '<span style="background: #28a745; color: white; padding: 3px 8px; border-radius: 3px;">✓ Approved</span>'
        elif obj.status == 'suspended':
            return '<span style="background: #ffc107; color: black; padding: 3px 8px; border-radius: 3px;">⏸ Suspended</span>'
        elif obj.status == 'rejected':
            return '<span style="background: #dc3545; color: white; padding: 3px 8px; border-radius: 3px;">✗ Rejected</span>'
        return '<span>Processed</span>'
    admin_actions.short_description = 'Actions'
    admin_actions.allow_tags = True  # ✅ ADD THIS to allow HTML
    
    def get_urls(self):
        """Add custom URLs for approve/reject actions"""
        from django.urls import path
        from django.shortcuts import redirect
        from django.contrib import messages
        
        def approve_supplier(request, supplier_id):
            supplier = SupplierProfile.objects.get(id=supplier_id)
            supplier.approve()
            messages.success(request, f'Supplier "{supplier.business_name}" has been approved.')
            return redirect('admin:suppliers_supplierprofile_changelist')
        
        def reject_supplier(request, supplier_id):
            supplier = SupplierProfile.objects.get(id=supplier_id)
            reason = request.GET.get('reason', 'Rejected by admin')
            supplier.reject(reason)
            messages.warning(request, f'Supplier "{supplier.business_name}" has been rejected.')
            return redirect('admin:suppliers_supplierprofile_changelist')
        
        urls = super().get_urls()
        custom_urls = [
            path('approve/<int:supplier_id>/', approve_supplier, name='supplier_approve'),
            path('reject/<int:supplier_id>/', reject_supplier, name='supplier_reject'),
        ]
        return custom_urls + urls
    
    def approve_suppliers(self, request, queryset):
        for supplier in queryset:
            supplier.approve()
        self.message_user(request, f"✅ Approved {queryset.count()} supplier(s)")
    approve_suppliers.short_description = "Approve selected suppliers"
    
    def reject_suppliers(self, request, queryset):
        reason = "Rejected by admin"
        for supplier in queryset:
            supplier.reject(reason)
        self.message_user(request, f"❌ Rejected {queryset.count()} supplier(s)")
    reject_suppliers.short_description = "Reject selected suppliers"
    
    def suspend_suppliers(self, request, queryset):
        for supplier in queryset:
            supplier.suspend("Suspended by admin")
        self.message_user(request, f"⏸️ Suspended {queryset.count()} supplier(s)")
    suspend_suppliers.short_description = "Suspend selected suppliers"


@admin.register(SupplierProduct)
class SupplierProductAdmin(admin.ModelAdmin):
    list_display = ['product', 'supplier', 'base_price', 'final_price', 'status', 'stock_quantity']
    list_filter = ['status', 'created_at', 'supplier']
    search_fields = ['product__name', 'supplier__business_name']
    actions = ['approve_products', 'reject_products']
    
    def approve_products(self, request, queryset):
        for product in queryset:
            product.approve()
        self.message_user(request, f"✅ Approved {queryset.count()} product(s)")
    approve_products.short_description = "Approve selected products"
    
    def reject_products(self, request, queryset):
        reason = "Rejected by admin"
        for product in queryset:
            product.reject(reason)
        self.message_user(request, f"❌ Rejected {queryset.count()} product(s)")
    reject_products.short_description = "Reject selected products"


@admin.register(SupplierOrder)
class SupplierOrderAdmin(admin.ModelAdmin):
    list_display = ['order', 'supplier', 'total_amount', 'commission', 'supplier_earnings', 'status', 'created_at']
    list_filter = ['status', 'created_at', 'supplier']
    readonly_fields = ['total_amount', 'commission', 'supplier_earnings']
    actions = ['mark_as_processing', 'mark_as_shipped', 'mark_as_delivered']
    
    def mark_as_processing(self, request, queryset):
        updated = queryset.update(status='processing')
        self.message_user(request, f"✅ Marked {updated} order(s) as processing")
    mark_as_processing.short_description = "Mark as Processing"
    
    def mark_as_shipped(self, request, queryset):
        updated = queryset.update(status='shipped')
        self.message_user(request, f"✅ Marked {updated} order(s) as shipped")
    mark_as_shipped.short_description = "Mark as Shipped"
    
    def mark_as_delivered(self, request, queryset):
        updated = queryset.update(status='delivered')
        self.message_user(request, f"✅ Marked {updated} order(s) as delivered")
    mark_as_delivered.short_description = "Mark as Delivered"


@admin.register(SupplierWithdrawal)
class SupplierWithdrawalAdmin(admin.ModelAdmin):
    list_display = ['supplier', 'amount', 'payment_method', 'status', 'request_date']
    list_filter = ['status', 'payment_method', 'request_date']
    actions = ['process_withdrawals', 'complete_withdrawals', 'fail_withdrawals']
    
    def get_urls(self):
        """Add custom URLs for withdrawal actions"""
        from django.urls import path
        from django.shortcuts import redirect
        from django.contrib import messages
        
        def process_withdrawal(request, withdrawal_id):
            withdrawal = SupplierWithdrawal.objects.get(id=withdrawal_id)
            if withdrawal.approve():
                messages.success(request, f'Withdrawal of ${withdrawal.amount} has been processed.')
            else:
                messages.error(request, f'Insufficient balance for this withdrawal.')
            return redirect('admin:suppliers_supplierwithdrawal_changelist')
        
        def complete_withdrawal(request, withdrawal_id):
            withdrawal = SupplierWithdrawal.objects.get(id=withdrawal_id)
            withdrawal.complete()
            messages.success(request, f'Withdrawal of ${withdrawal.amount} has been completed.')
            return redirect('admin:suppliers_supplierwithdrawal_changelist')
        
        def fail_withdrawal(request, withdrawal_id):
            withdrawal = SupplierWithdrawal.objects.get(id=withdrawal_id)
            reason = request.GET.get('reason', 'Failed by admin')
            withdrawal.fail(reason)
            messages.warning(request, f'Withdrawal of ${withdrawal.amount} has been marked as failed.')
            return redirect('admin:suppliers_supplierwithdrawal_changelist')
        
        urls = super().get_urls()
        custom_urls = [
            path('process/<int:withdrawal_id>/', process_withdrawal, name='withdrawal_process'),
            path('complete/<int:withdrawal_id>/', complete_withdrawal, name='withdrawal_complete'),
            path('fail/<int:withdrawal_id>/', fail_withdrawal, name='withdrawal_fail'),
        ]
        return custom_urls + urls
    
    def process_withdrawals(self, request, queryset):
        processed = 0
        for withdrawal in queryset:
            if withdrawal.approve():
                processed += 1
        self.message_user(request, f"✅ Processed {processed} withdrawal(s)")
    process_withdrawals.short_description = "Process selected withdrawals"
    
    def complete_withdrawals(self, request, queryset):
        for withdrawal in queryset:
            withdrawal.complete()
        self.message_user(request, f"✅ Completed {queryset.count()} withdrawal(s)")
    complete_withdrawals.short_description = "Complete selected withdrawals"
    
    def fail_withdrawals(self, request, queryset):
        reason = "Failed by admin"
        for withdrawal in queryset:
            withdrawal.fail(reason)
        self.message_user(request, f"❌ Failed {queryset.count()} withdrawal(s)")
    fail_withdrawals.short_description = "Fail selected withdrawals"


@admin.register(SupplierNotification)
class SupplierNotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'supplier', 'is_read', 'created_at']
    list_filter = ['is_read', 'created_at']
    search_fields = ['title', 'supplier__business_name']