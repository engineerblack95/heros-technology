from django.db import models
from django.utils.text import slugify
from django.contrib.auth.models import User
import os
from django.core.exceptions import ValidationError


def product_image_upload_to(instance, filename):
    """
    Generate unique file path for product image uploads.
    Organizes images by category name.
    """
    # Get file extension
    ext = filename.split('.')[-1].lower()
    # Create new filename with product slug
    new_filename = f"{instance.slug}.{ext}" if instance.slug else f"{instance.name}.{ext}"
    # Return path: products/category_name/product_name.jpg
    return f"products/{instance.category.name.replace(' ', '_')}/{new_filename}"


def validate_image_file(value):
    """Validate that uploaded file is an image"""
    valid_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in valid_extensions:
        raise ValidationError(f'Unsupported file extension. Allowed: {", ".join(valid_extensions)}')


# ========================
# CATEGORY MODEL
# ========================
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Optional: Add category image
    category_image = models.ImageField(
        upload_to='categories/', 
        blank=True, 
        null=True,
        help_text="Category image for display"
    )

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Categories'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# ========================
# PRODUCT MODEL (UPDATED)
# ========================
class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    
    # ✅ CHANGED: From URLField to ImageField
    image = models.ImageField(
        upload_to=product_image_upload_to,
        blank=True,
        null=True,
        validators=[validate_image_file],
        help_text="Upload product image (JPG, PNG, GIF, WEBP)"
    )
    
    # Keep image_url for backward compatibility (optional)
    image_url = models.URLField(
        max_length=500, 
        blank=True, 
        null=True, 
        help_text="Paste the image URL here (optional, if no image uploaded)"
    )
    
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_image_url(self):
        """Helper method to get the image URL (uploaded image or URL fallback)"""
        if self.image and self.image.url:
            return self.image.url
        return self.image_url or None

    def __str__(self):
        return f"{self.name} ({self.category.name})"


# ========================
# TEAM MEMBER MODEL (for About Us page)
# ========================
class TeamMember(models.Model):
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=100)
    bio = models.TextField(blank=True)
    image = models.ImageField(upload_to="team/", blank=True, null=True)
    linkedin = models.URLField(blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    order = models.PositiveIntegerField(default=0, help_text="Display order in the About Us page")

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Team Member"
        verbose_name_plural = "Team Members"

    def __str__(self):
        return f"{self.name} ({self.role})"