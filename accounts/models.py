# accounts/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.exceptions import ValidationError
import uuid


def profile_upload_to(instance, filename):
    """
    Save profile pictures to MEDIA_ROOT/profile_pics/<username>_<uuid>.<ext>
    If instance.user not available for some reason, fall back to 'unknown'.
    """
    ext = filename.split('.')[-1] if '.' in filename else 'jpg'
    username = getattr(instance.user, 'username', 'unknown')
    filename = f"{username}_{uuid.uuid4().hex}.{ext}"
    return f"profile_pics/{filename}"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    profile_picture = models.ImageField(upload_to=profile_upload_to, blank=True, null=True)
    phone_number = models.CharField(max_length=30, blank=True, null=True)
    address = models.CharField(max_length=255, blank=True, null=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "User profile"
        verbose_name_plural = "User profiles"

    def __str__(self):
        return f"{self.user.username}"


class OTPCode(models.Model):
    """
    Stores one-time codes for email/phone login.
    - email: optional (we store it for lookup and audit)
    - user: optional FK (may be null for email-only cases, but in your flow we set it)
    """
    email = models.EmailField(blank=True, null=True, db_index=True)  # Added db_index for faster lookup
    user = models.ForeignKey(User, on_delete=models.CASCADE, blank=True, null=True, related_name='otp_codes')
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    valid_until = models.DateTimeField()
    used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['email', 'code']),
            models.Index(fields=['user', 'code']),
        ]

    def is_expired(self):
        return timezone.now() > self.valid_until

    def mark_used(self):
        self.used = True
        self.save(update_fields=['used'])

    def __str__(self):
        return f"{self.email or (self.user.email if self.user else 'unknown')} - {self.code}"


# --- Signals: ensure a profile exists for each user ---
@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    """
    Create a UserProfile automatically when a new User is created.
    If the user already exists, ensure the profile exists (get_or_create).
    """
    if created:
        UserProfile.objects.create(user=instance)
    else:
        # Ensure profile exists for existing users (safe)
        UserProfile.objects.get_or_create(user=instance)


# --- NEW: Ensure email uniqueness and set username from email ---
@receiver(pre_save, sender=User)
def ensure_unique_email_and_username(sender, instance, **kwargs):
    """
    Ensure that:
    1. Email is unique across all users
    2. Username is set to email if not provided
    3. No duplicate emails
    """
    # If this is a new user or email has changed
    if instance.pk:
        # Existing user - check if email changed
        original = User.objects.get(pk=instance.pk)
        if original.email != instance.email:
            # Check if new email already exists
            if User.objects.filter(email=instance.email).exclude(pk=instance.pk).exists():
                raise ValidationError(f"A user with email {instance.email} already exists.")
    else:
        # New user - check if email already exists
        if User.objects.filter(email=instance.email).exists():
            raise ValidationError(f"A user with email {instance.email} already exists.")
    
    # Set username to email if username is empty or is the default
    if not instance.username or instance.username == '':
        instance.username = instance.email
    else:
        # Ensure username is also unique
        if User.objects.filter(username=instance.username).exclude(pk=instance.pk).exists():
            # If username exists, create a unique one using email
            base_username = instance.email.split('@')[0]
            counter = 1
            username = base_username
            while User.objects.filter(username=username).exclude(pk=instance.pk).exists():
                username = f"{base_username}{counter}"
                counter += 1
            instance.username = username


# --- Helper function to get user by email ---
def get_user_by_email(email):
    """
    Helper function to get a user by email.
    """
    try:
        return User.objects.get(email__iexact=email)
    except User.DoesNotExist:
        return None