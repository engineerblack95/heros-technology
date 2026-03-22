from django.db import models
from django.conf import settings
from products.models import Product

User = settings.AUTH_USER_MODEL


# ========================
# CART MODEL
# ========================
class Cart(models.Model):
    """
    Represents a shopping cart for both authenticated and anonymous users.
    - Authenticated users: cart linked to user account
    - Anonymous users: cart linked via session_id
    """
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='cart'
    )
    session_id = models.CharField(
        max_length=255, 
        null=True, 
        blank=True, 
        db_index=True,
        help_text="Session ID for anonymous users"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ['user', 'session_id']  # Ensure one cart per user/session
        verbose_name = "Shopping Cart"
        verbose_name_plural = "Shopping Carts"

    def __str__(self):
        if self.user:
            return f"Cart for {self.user.username} (ID: {self.id})"
        return f"Cart for session {self.session_id} (ID: {self.id})"

    @property
    def total(self):
        """Calculate cart total"""
        return sum(item.line_total for item in self.items.all())

    @property
    def item_count(self):
        """Get total number of items in cart"""
        return sum(item.quantity for item in self.items.all())

    @property
    def is_empty(self):
        """Check if cart is empty"""
        return self.items.count() == 0


# ========================
# CART ITEM MODEL
# ========================
class CartItem(models.Model):
    """
    Individual items within a shopping cart.
    Each item represents a specific product with quantity.
    """
    cart = models.ForeignKey(
        Cart, 
        on_delete=models.CASCADE, 
        related_name='items'
    )
    product = models.ForeignKey(
        Product, 
        on_delete=models.CASCADE,
        related_name='cart_items'
    )
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-added_at']
        unique_together = ['cart', 'product']  # One product per cart
        verbose_name = "Cart Item"
        verbose_name_plural = "Cart Items"

    def __str__(self):
        return f"{self.quantity} × {self.product.name} in Cart #{self.cart.id}"

    @property
    def line_total(self):
        """Calculate line total for this item"""
        return self.product.price * self.quantity

    def clean(self):
        """Validate quantity against product stock"""
        from django.core.exceptions import ValidationError
        if self.quantity > self.product.stock:
            raise ValidationError({
                'quantity': f'Only {self.product.stock} items available for {self.product.name}'
            })

    def save(self, *args, **kwargs):
        self.full_clean()  # Run validation
        super().save(*args, **kwargs)