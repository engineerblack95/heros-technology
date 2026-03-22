from django.contrib import admin
from .models import Cart, CartItem


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ['line_total']
    fields = ['product', 'quantity', 'line_total']


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'session_id', 'item_count', 'total', 'created_at', 'updated_at']
    list_filter = ['created_at', 'updated_at']
    search_fields = ['user__username', 'user__email', 'session_id']
    readonly_fields = ['item_count', 'total', 'created_at', 'updated_at']
    inlines = [CartItemInline]
    
    fieldsets = (
        ('Cart Owner', {
            'fields': ('user', 'session_id')
        }),
        ('Cart Summary', {
            'fields': ('item_count', 'total')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ['id', 'cart', 'product', 'quantity', 'line_total', 'added_at']
    list_filter = ['added_at', 'updated_at']
    search_fields = ['product__name', 'cart__user__username']
    readonly_fields = ['line_total', 'added_at', 'updated_at']
    
    fieldsets = (
        ('Item Details', {
            'fields': ('cart', 'product', 'quantity')
        }),
        ('Calculated', {
            'fields': ('line_total',)
        }),
        ('Timestamps', {
            'fields': ('added_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )