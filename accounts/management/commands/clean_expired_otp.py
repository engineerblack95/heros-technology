# accounts/management/commands/clean_expired_otp.py
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import OTPCode

class Command(BaseCommand):
    help = 'Delete expired OTP codes'

    def handle(self, *args, **options):
        expired_count = OTPCode.objects.filter(valid_until__lt=timezone.now()).delete()
        self.stdout.write(
            self.style.SUCCESS(f'Deleted {expired_count[0]} expired OTP codes')
        )