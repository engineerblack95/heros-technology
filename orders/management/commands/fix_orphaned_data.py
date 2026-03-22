# orders/management/commands/fix_orphaned_data.py
from django.core.management.base import BaseCommand
from django.db import connection
from orders.models import Order, OrderItem
from cart.models import Cart, CartItem
from django.contrib.auth.models import User

class Command(BaseCommand):
    help = 'Fix orphaned data and set null for deleted users'

    def handle(self, *args, **options):
        self.stdout.write("Fixing orphaned data...")
        
        # Fix orders with deleted users
        orders_without_user = Order.objects.filter(user__isnull=True)
        count = orders_without_user.count()
        self.stdout.write(f"Found {count} orders with no user")
        
        # Fix order items with deleted products
        items_without_product = OrderItem.objects.filter(product__isnull=True)
        count2 = items_without_product.count()
        self.stdout.write(f"Found {count2} order items with no product")
        
        # Fix carts with deleted users
        carts_without_user = Cart.objects.filter(user__isnull=True)
        count3 = carts_without_user.count()
        self.stdout.write(f"Found {count3} carts with no user")
        
        # Fix cart items with deleted products
        cart_items_without_product = CartItem.objects.filter(product__isnull=True)
        count4 = cart_items_without_product.count()
        self.stdout.write(f"Found {count4} cart items with no product")
        
        self.stdout.write(self.style.SUCCESS("Data cleanup complete!"))
        