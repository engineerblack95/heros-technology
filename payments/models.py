from django.db import models
from django.conf import settings
# Remove this direct import: from orders.models import Order
from cryptography.fernet import Fernet
import base64
import json

# Create your models here.

class PaymentTransaction(models.Model):
    """Track all payment transactions"""
    # Define payment method choices locally to avoid circular import
    PAYMENT_METHOD_CHOICES = [
        ('card', 'Credit/Debit Card'),
        ('mobile_money', 'Mobile Money'),
        ('bank_transfer', 'Bank Transfer'),
    ]
    
    # Use string reference for Order foreign key instead of direct import
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='payment_transactions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    
    # Flutterwave specific fields
    tx_ref = models.CharField(max_length=255, unique=True, db_index=True)
    flutterwave_id = models.CharField(max_length=255, blank=True, null=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default='RWF')
    
    # Payment method details - Use locally defined choices
    payment_method = models.CharField(max_length=50, choices=PAYMENT_METHOD_CHOICES)
    phone_number = models.CharField(max_length=20, blank=True, null=True)  # For mobile money
    network = models.CharField(max_length=50, blank=True, null=True)  # MTN, Airtel, etc.
    
    # Status tracking
    STATUS_CHOICES = [
        ('initiated', 'Initiated'),
        ('pending', 'Pending'),
        ('successful', 'Successful'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='initiated')
    
    # Response data
    request_data = models.JSONField(blank=True, null=True)
    response_data = models.JSONField(blank=True, null=True)
    webhook_data = models.JSONField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Transaction {self.tx_ref} - {self.status}"


class MobileMoneyPayment(models.Model):
    """Store mobile money specific details"""
    NETWORK_CHOICES = [
        ('MTN', 'MTN Rwanda'),
        ('AIRTEL', 'Airtel Rwanda'),
    ]
    
    transaction = models.OneToOneField(PaymentTransaction, on_delete=models.CASCADE, related_name='mobile_money')
    network = models.CharField(max_length=20, choices=NETWORK_CHOICES)
    phone_number = models.CharField(max_length=20)
    voucher = models.CharField(max_length=255, blank=True, null=True)  # For Airtel voucher
    
    def __str__(self):
        return f"{self.network} - {self.phone_number}"


class CardPayment(models.Model):
    """Store card payment details (encrypted)"""
    transaction = models.OneToOneField(PaymentTransaction, on_delete=models.CASCADE, related_name='card')
    card_last4 = models.CharField(max_length=4)
    card_type = models.CharField(max_length=50)
    card_expiry = models.CharField(max_length=7)  # MM/YYYY
    # Store encrypted card token, not actual card number
    card_token = models.TextField()
    
    def __str__(self):
        return f"{self.card_type} ending in {self.card_last4}"