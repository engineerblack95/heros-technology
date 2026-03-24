from django.db import models
from django.conf import settings
from products.models import Product
from decimal import Decimal
from django.utils import timezone
import uuid
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

User = settings.AUTH_USER_MODEL


def generate_tracking_number():
    """Generate a unique tracking number like TRK-20251113-ABC12345"""
    short = uuid.uuid4().hex[:8].upper()
    return f"TRK-{timezone.now().strftime('%Y%m%d')}-{short}"


class Order(models.Model):
    # --- Order Status Choices ---
    STATUS_PENDING = 'pending'
    STATUS_PAID = 'paid'
    STATUS_PROCESSING = 'processing'
    STATUS_SHIPPED = 'shipped'
    STATUS_DELIVERED = 'delivered'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_PAID, 'Paid'),
        (STATUS_PROCESSING, 'Processing'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_DELIVERED, 'Delivered'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]
    
    # --- Payment Method Choices ---
    PAYMENT_METHOD_CHOICES = [
        ('card', 'Credit/Debit Card'),
        ('mobile_money', 'Mobile Money'),
        ('bank_transfer', 'Bank Transfer'),
    ]
    
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]
    
    # --- Fields ---
    user = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,  # Changed from CASCADE to SET_NULL
        null=True, 
        blank=True, 
        related_name='orders'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    payment_reference = models.CharField(max_length=255, blank=True, null=True)
    note = models.TextField(blank=True, null=True)

    # --- Shipping / Billing fields ---
    full_name = models.CharField(max_length=255, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True, null=True)
    shipping_address = models.TextField(blank=True, null=True)
    billing_address = models.TextField(blank=True, null=True)
    
    # --- Tracking Number ---
    tracking_number = models.CharField(
        max_length=64, blank=True, null=True, unique=True, db_index=True
    )
    
    # --- Payment Fields ---
    payment_method = models.CharField(
        max_length=50, 
        choices=PAYMENT_METHOD_CHOICES, 
        default='mobile_money'
    )
    payment_status = models.CharField(
        max_length=20, 
        choices=PAYMENT_STATUS_CHOICES, 
        default='pending'
    )
    transaction_id = models.CharField(max_length=255, blank=True, null=True)
    flutterwave_tx_ref = models.CharField(max_length=255, blank=True, null=True, unique=True)
    payment_date = models.DateTimeField(blank=True, null=True)
    payment_response = models.JSONField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        if self.user:
            user_display = self.user.username
        else:
            user_display = "Deleted User"
        return f"Order #{self.id} - {user_display} - {self.get_status_display()}"

    def save(self, *args, **kwargs):
        """Auto-generate tracking number if missing."""
        if not self.tracking_number:
            for _ in range(5):
                candidate = generate_tracking_number()
                if not Order.objects.filter(tracking_number=candidate).exists():
                    self.tracking_number = candidate
                    break
            else:
                self.tracking_number = f"TRK-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)
    
    def mark_as_paid(self, transaction_id, payment_data=None):
        """Mark order as paid"""
        self.payment_status = 'paid'
        self.transaction_id = transaction_id
        self.payment_date = timezone.now()
        if payment_data:
            self.payment_response = payment_data
        self.status = self.STATUS_PAID
        self.save()
    
    def mark_as_failed(self, payment_data=None):
        """Mark order as failed"""
        self.payment_status = 'failed'
        if payment_data:
            self.payment_response = payment_data
        self.save()


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    def save(self, *args, **kwargs):
        """Ensure line_total is always consistent with unit_price * quantity."""
        self.line_total = self.unit_price * self.quantity
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product_name} x{self.quantity} (Order #{self.order.id})"


# ============== SIGNALS ==============

# Import email utils inside function to avoid circular imports
def get_email_sender():
    from .utils.email_utils import OrderEmailSender
    return OrderEmailSender

@receiver(post_save, sender=Order)
def order_post_save(sender, instance, created, **kwargs):
    """Send emails based on order events"""
    try:
        OrderEmailSender = get_email_sender()
        
        if created:
            # New order created
            OrderEmailSender.send_order_confirmation(instance)
            OrderEmailSender.send_admin_notification(instance)
        else:
            # Check if status changed
            if hasattr(instance, '_original_status'):
                if instance._original_status != instance.status:
                    OrderEmailSender.send_order_status_update(instance)
            
            # Check if payment status changed to paid
            if hasattr(instance, '_original_payment_status'):
                if (instance._original_payment_status != 'paid' 
                    and instance.payment_status == 'paid'):
                    OrderEmailSender.send_payment_confirmation(instance)
    except Exception as e:
        # Don't let email failures break the app
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error sending order email: {e}")


def track_order_changes(sender, instance, **kwargs):
    """Track original values before save"""
    if instance.pk:
        try:
            old_instance = sender.objects.get(pk=instance.pk)
            instance._original_status = old_instance.status
            instance._original_payment_status = old_instance.payment_status
        except sender.DoesNotExist:
            pass


# ============== SUPPLIER ORDER SIGNAL ==============
# This creates SupplierOrder records when a regular order is placed

@receiver(post_save, sender=Order)
def create_supplier_orders(sender, instance, created, **kwargs):
    """
    When an order is created, create SupplierOrder records for each supplier
    whose products are in the order.
    """
    from suppliers.models import SupplierOrder, SupplierProduct
    
    if created:
        # Group order items by supplier
        supplier_items = {}
        
        for item in instance.items.all():
            # Check if this product belongs to a supplier
            try:
                supplier_product = SupplierProduct.objects.get(product=item.product)
                supplier = supplier_product.supplier
                
                if supplier.id not in supplier_items:
                    supplier_items[supplier.id] = {
                        'supplier': supplier,
                        'items': [],
                        'total': 0
                    }
                
                line_total = item.unit_price * item.quantity
                commission = line_total * (supplier.commission_rate / 100)
                supplier_earnings = line_total - commission
                
                supplier_items[supplier.id]['items'].append(item)
                supplier_items[supplier.id]['total'] += line_total
                
            except SupplierProduct.DoesNotExist:
                # Regular product, not from supplier - skip
                pass
        
        # Create SupplierOrder for each supplier
        for supplier_id, data in supplier_items.items():
            supplier = data['supplier']
            total_amount = data['total']
            commission = total_amount * (supplier.commission_rate / 100)
            supplier_earnings = total_amount - commission
            
            # FIXED: Store the created SupplierOrder in a variable
            supplier_order = SupplierOrder.objects.create(
                order=instance,
                supplier=supplier,
                total_amount=total_amount,
                commission=commission,
                supplier_earnings=supplier_earnings,
                status='pending'
            )
            
            # Create notification for supplier about new order
            from suppliers.models import SupplierNotification
            SupplierNotification.objects.create(
                supplier=supplier,
                title="New Order Received",
                message=f"You have received a new order (#{instance.id}) worth ${total_amount}. Please process it soon.",
                link=f"/suppliers/orders/{supplier_order.id}/"  # FIXED: Now supplier_order is defined
            )


# Connect the pre_save signal
pre_save.connect(track_order_changes, sender=Order)