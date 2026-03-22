# accounts/admin.py
from django.contrib import admin
from .models import UserProfile, OTPCode
from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone_number', 'joined_at')
    search_fields = ('user__username', 'user__email', 'phone_number')

@admin.register(OTPCode)
class OTPCodeAdmin(admin.ModelAdmin):
    list_display = ('email', 'user', 'code', 'valid_until', 'used', 'attempts')
    search_fields = ('email', 'user__username', 'code')

    
