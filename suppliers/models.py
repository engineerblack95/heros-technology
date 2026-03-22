# suppliers/models.py
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.urls import reverse
from products.models import Product, Category
from decimal import Decimal
import uuid

User = settings.AUTH_USER_MODEL


class SupplierProfile(models.Model):
    """Extended profile for suppliers"""
    
    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('suspended', 'Suspended'),
        ('rejected', 'Rejected'),
    ]
    
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name='supplier_profile'
    )
    business_name = models.CharField(max_length=200)
    business_registration = models.CharField(max_length=100, blank=True, null=True)
    tax_id = models.CharField(max_length=100, blank=True, null=True)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default='Rwanda')
    website = models.URLField(blank=True, null=True)
    description = models.TextField(help_text="Tell us about your business")
    
    # Documents
    business_license = models.FileField(
        upload_to='supplier_documents/licenses/',
        blank=True, 
        null=True
    )
    id_document = models.FileField(
        upload_to='supplier_documents/ids/',
        blank=True, 
        null=True
    )
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    approved_at = models.DateTimeField(blank=True, null=True)
    rejection_reason = models.TextField(blank=True, null=True)
    
    # Financial
    commission_rate = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=10.00, 
        help_text="Commission percentage taken from each sale"
    )
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_earned = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Tracking
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Supplier Profile"
        verbose_name_plural = "Supplier Profiles"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.business_name} ({self.user.email})"
    
    def approve(self):
        """Approve supplier"""
        self.status = 'approved'
        self.approved_at = timezone.now()
        self.save()
        
        # Send approval email
        self._send_approval_email()
    
    def suspend(self, reason=None):
        """Suspend supplier"""
        self.status = 'suspended'
        if reason:
            self.rejection_reason = reason
        self.save()
        
        # Suspend all products
        self.products.update(status='suspended')
    
    def reject(self, reason):
        """Reject supplier application"""
        self.status = 'rejected'
        self.rejection_reason = reason
        self.save()
    
    def add_earnings(self, amount):
        """Add earnings to supplier balance"""
        self.total_earned += amount
        self.balance += amount
        self.save()
    
    def deduct_balance(self, amount):
        """Deduct from balance (for withdrawals)"""
        if self.balance >= amount:
            self.balance -= amount
            self.save()
            return True
        return False
    
    @property
    def is_approved(self):
        return self.status == 'approved'
    
    @property
    def active_products_count(self):
        return self.products.filter(
            status='approved',
            product__is_available=True
        ).count()
    
    def _send_approval_email(self):
        """Send approval email to supplier"""
        from django.core.mail import send_mail
        from django.conf import settings
        
        subject = f"Supplier Application Approved - {self.business_name}"
        message = f"""
        Hello {self.user.get_full_name() or self.user.username},
        
        Congratulations! Your supplier application for "{self.business_name}" has been approved.
        
        You can now:
        - Log in to your supplier dashboard
        - Upload products for sale
        - Track your sales and earnings
        
        Login here: {settings.SITE_URL}/suppliers/dashboard/
        
        Thank you for partnering with Heros Technology Ltd!
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[self.user.email],
            fail_silently=True,
        )


class SupplierProduct(models.Model):
    """Products uploaded by suppliers"""
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('out_of_stock', 'Out of Stock'),
        ('suspended', 'Suspended'),
    ]
    
    supplier = models.ForeignKey(
        SupplierProfile, 
        on_delete=models.CASCADE, 
        related_name='products'
    )
    product = models.OneToOneField(
        Product, 
        on_delete=models.CASCADE, 
        related_name='supplier_product'
    )
    
    # Supplier-specific fields
    stock_quantity = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False)
    featured_until = models.DateTimeField(blank=True, null=True)
    
    # Pricing
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    final_price = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    rejection_reason = models.TextField(blank=True, null=True)
    
    # Tracking
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(blank=True, null=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Supplier Product"
        verbose_name_plural = "Supplier Products"
    
    def save(self, *args, **kwargs):
        """Calculate final price with commission"""
        if self.base_price:
            commission = self.base_price * (self.supplier.commission_rate / 100)
            self.final_price = self.base_price + commission
        
        # Update product availability
        if self.product:
            self.product.price = self.final_price
            self.product.stock = self.stock_quantity
            self.product.is_available = self.stock_quantity > 0
            self.product.save()
        
        super().save(*args, **kwargs)
    
    def approve(self):
        """Approve product"""
        self.status = 'approved'
        self.approved_at = timezone.now()
        self.product.is_available = True
        self.product.save()
        self.save()
    
    def reject(self, reason):
        """Reject product"""
        self.status = 'rejected'
        self.rejection_reason = reason
        self.product.is_available = False
        self.product.save()
        self.save()
    
    def update_stock(self, quantity_sold):
        """Update stock after sale"""
        self.stock_quantity -= quantity_sold
        if self.stock_quantity <= 0:
            self.status = 'out_of_stock'
            self.product.is_available = False
        self.product.stock = self.stock_quantity
        self.product.is_available = self.stock_quantity > 0
        self.product.save()
        self.save()
    
    def __str__(self):
        return f"{self.product.name} - {self.supplier.business_name}"


class SupplierOrder(models.Model):
    """Track orders per supplier"""
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]
    
    order = models.ForeignKey(
        'orders.Order', 
        on_delete=models.CASCADE, 
        related_name='supplier_orders'
    )
    supplier = models.ForeignKey(
        SupplierProfile, 
        on_delete=models.CASCADE, 
        related_name='orders'
    )
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    commission = models.DecimalField(max_digits=12, decimal_places=2)
    supplier_earnings = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Supplier Order"
        verbose_name_plural = "Supplier Orders"
    
    def __str__(self):
        return f"Order #{self.order.id} - {self.supplier.business_name}"
    
    def mark_as_shipped(self):
        """Mark order as shipped"""
        self.status = 'shipped'
        self.save()
    
    def mark_as_delivered(self):
        """Mark order as delivered"""
        self.status = 'delivered'
        self.save()
        
        # Add earnings to supplier balance
        self.supplier.add_earnings(self.supplier_earnings)


class SupplierWithdrawal(models.Model):
    """Track supplier withdrawals"""
    
    PAYMENT_METHOD_CHOICES = [
        ('bank_transfer', 'Bank Transfer'),
        ('mobile_money', 'Mobile Money'),
        ('paypal', 'PayPal'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    supplier = models.ForeignKey(
        SupplierProfile, 
        on_delete=models.CASCADE, 
        related_name='withdrawals'
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=50, choices=PAYMENT_METHOD_CHOICES)
    account_details = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    request_date = models.DateTimeField(auto_now_add=True)
    processed_date = models.DateTimeField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    transaction_reference = models.CharField(max_length=255, blank=True, null=True)
    
    class Meta:
        ordering = ['-request_date']
        verbose_name = "Supplier Withdrawal"
        verbose_name_plural = "Supplier Withdrawals"
    
    def __str__(self):
        return f"{self.supplier.business_name} - ${self.amount} ({self.status})"
    
    def approve(self, reference=None):
        """Approve withdrawal request"""
        if self.supplier.deduct_balance(self.amount):
            self.status = 'processing'
            self.transaction_reference = reference
            self.processed_date = timezone.now()
            self.save()
            return True
        return False
    
    def complete(self):
        """Complete withdrawal"""
        self.status = 'completed'
        self.save()
    
    def fail(self, reason):
        """Fail withdrawal"""
        self.status = 'failed'
        self.notes = reason
        self.save()


class SupplierNotification(models.Model):
    """Notifications for suppliers"""
    
    supplier = models.ForeignKey(
        SupplierProfile, 
        on_delete=models.CASCADE, 
        related_name='notifications'
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    link = models.CharField(max_length=500, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.supplier.business_name}"
    
    def mark_as_read(self):
        self.is_read = True
        self.save()