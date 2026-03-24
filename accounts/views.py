# accounts/views.py
import random
from datetime import timedelta
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, get_user_model
from django.contrib import messages
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Sum
from django.core.exceptions import ValidationError

from .forms import (
    SignUpForm,
    OTPRequestForm,
    OTPVerifyForm,
    UserForm,
    UserProfileForm,
)
from .utils import create_and_send_otp
from .models import OTPCode

# Import the Order model (make sure orders app exists)
from orders.models import Order
from cart.models import Cart

User = get_user_model()


# ----------------------------
# 🧩 Signup
# ----------------------------
def signup_view(request):
    """
    Allow user to sign up using email/password.
    After signup, prompt them to log in via OTP.
    """
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            try:
                user = form.save()
                messages.success(request, "Account created successfully! You can now request an OTP to log in.")
                return redirect('accounts:otp_request')
            except ValidationError as e:
                messages.error(request, str(e))
        else:
            # Display form errors
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
    else:
        form = SignUpForm()
    return render(request, 'accounts/signup.html', {'form': form})


# ----------------------------
# ✉️ OTP Request
# ----------------------------
def otp_request_view(request):
    """
    User enters email → system generates OTP → sends via email.
    """
    if request.method == 'POST':
        form = OTPRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email'].strip().lower()
            
            # Find user by email (case insensitive)
            try:
                user = User.objects.get(email__iexact=email)
            except User.DoesNotExist:
                messages.error(request, "No account found with that email. Please sign up first.")
                return redirect('accounts:signup')
            except User.MultipleObjectsReturned:
                # Handle duplicate emails (shouldn't happen after fixes)
                messages.error(request, "Multiple accounts found with this email. Please contact support.")
                return redirect('accounts:signup')

            # Generate & send OTP
            create_and_send_otp(email=email, user=user)

            # Save email in session for verification view
            request.session['otp_email'] = email

            messages.success(request, "OTP sent to your email. Check inbox or spam folder.")
            return redirect('accounts:otp_verify')
        else:
            # Display form errors
            for error in form.errors.get('email', []):
                messages.error(request, error)
    else:
        form = OTPRequestForm()

    return render(request, 'accounts/otp_request.html', {'form': form})


# ----------------------------
# ✅ OTP Verify
# ----------------------------
def otp_verify_view(request):
    """
    User enters the OTP they received → system validates & logs them in.
    """
    session_email = request.session.get('otp_email')

    if request.method == 'POST':
        form = OTPVerifyForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email') or session_email
            code = form.cleaned_data['code'].strip()

            if not email:
                messages.error(request, "Missing email — please request a new OTP.")
                return redirect('accounts:otp_request')

            # Look up OTP
            otp_qs = OTPCode.objects.filter(
                email__iexact=email,
                code=code,
                used=False
            ).order_by('-created_at')

            if not otp_qs.exists():
                messages.error(request, "Invalid OTP code. Please try again.")
                return render(request, 'accounts/otp_verify.html', {'form': form})

            otp = otp_qs.first()

            if otp.is_expired():
                messages.error(request, "OTP has expired. Please request a new one.")
                return redirect('accounts:otp_request')

            # Mark OTP as used
            otp.mark_used()

            user = otp.user
            if not user:
                messages.error(request, "No user associated with this OTP.")
                return redirect('accounts:otp_request')

            # Log the user in
            login(request, user)

            # Cleanup session
            request.session.pop('otp_email', None)

            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
            
            # Redirect to next page or dashboard
            next_url = request.GET.get('next', 'accounts:dashboard')
            return redirect(next_url)
        else:
            # Display form errors
            if form.errors.get('code'):
                messages.error(request, form.errors['code'][0])
    else:
        email = request.GET.get('email') or session_email
        form = OTPVerifyForm(initial={'email': email} if email else None)

    return render(request, 'accounts/otp_verify.html', {'form': form})


# ----------------------------
# 🏠 Dashboard (Updated with Redirect Logic)
# ----------------------------
@login_required
def dashboard_view(request):
    """
    Redirect to appropriate dashboard based on user type:
    - If user is an approved supplier -> Supplier Dashboard
    - If user is admin -> Admin Dashboard
    - Otherwise -> Customer Dashboard
    """
    user = request.user
    
    # ✅ Check if user is an approved supplier
    if hasattr(user, 'supplier_profile') and user.supplier_profile.status == 'approved':
        return redirect('suppliers:dashboard')
    
    # ✅ Check if user is admin/staff
    if user.is_staff:
        return redirect('orders:admin_dashboard')
    
    # ✅ Otherwise, show customer dashboard
    profile = getattr(user, 'profile', None)

    # Orders for this user
    orders_qs = Order.objects.filter(user=user).order_by('-created_at')

    # Recent orders (limit 5)
    recent_orders = orders_qs[:5]

    # Total spent (only PAID orders)
    total_agg = orders_qs.filter(status=Order.STATUS_PAID).aggregate(total_spent=Sum('total'))
    total_spent = total_agg.get('total_spent') or Decimal('0.00')

    order_count = orders_qs.count()

    # Get cart count from database model
    try:
        cart = Cart.objects.get(user=user)
        cart_count = cart.item_count
    except Cart.DoesNotExist:
        cart_count = 0

    context = {
        'profile': profile,
        'recent_orders': recent_orders,
        'total_spent': total_spent,
        'order_count': order_count,
        'cart_count': cart_count,
    }
    return render(request, 'accounts/dashboard.html', context)


# ----------------------------
# 🚪 Logout
# ----------------------------
def logout_view(request):
    """
    Log the user out and redirect to homepage.
    """
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('/')


# ----------------------------
# ✏️ Edit Profile
# ----------------------------
@login_required
def edit_profile(request):
    """
    Allow user to update their personal info and profile details.
    """
    user = request.user
    profile = getattr(user, 'profile', None)

    if request.method == 'POST':
        user_form = UserForm(request.POST, instance=user)
        profile_form = UserProfileForm(request.POST, request.FILES, instance=profile)

        if user_form.is_valid() and profile_form.is_valid():
            try:
                user_form.save()
                profile_form.save()
                messages.success(request, "Your profile has been updated successfully.")
                return redirect('accounts:dashboard')
            except ValidationError as e:
                messages.error(request, str(e))
        else:
            # Display form errors
            for field, errors in user_form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
            for field, errors in profile_form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
    else:
        user_form = UserForm(instance=user)
        profile_form = UserProfileForm(instance=profile)

    context = {
        'user_form': user_form,
        'profile_form': profile_form,
    }
    return render(request, 'accounts/edit_profile.html', context)


# ----------------------------
# 🔄 Resend OTP
# ----------------------------
def otp_resend_view(request):
    """
    User can resend OTP if previous one didn't arrive.
    """
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()

        if not email:
            messages.error(request, "Please enter your email.")
            return redirect("accounts:otp_request")

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            messages.error(request, "No account found with that email.")
            return redirect("accounts:signup")
        except User.MultipleObjectsReturned:
            messages.error(request, "Multiple accounts found. Please contact support.")
            return redirect("accounts:otp_request")

        # Generate new OTP
        code = f"{random.randint(100000, 999999):06d}"
        valid_until = timezone.now() + timedelta(minutes=5)

        OTPCode.objects.create(
            user=user,
            email=user.email,
            code=code,
            valid_until=valid_until,
            used=False,
            attempts=0,
        )

        # Prepare and send email (use HTML template)
        from .utils import create_and_send_otp
        create_and_send_otp(email=user.email, user=user)

        # Save for verify step
        request.session['otp_email'] = user.email

        messages.success(request, "A new OTP has been sent to your email.")
        return redirect("accounts:otp_verify")

    # For GET request → simple form for email entry
    return render(request, "accounts/otp_resend.html")


# ----------------------------
# Helper: Check if email exists
# ----------------------------
def check_email_exists(request):
    """
    AJAX endpoint to check if email already exists (for real-time validation)
    """
    from django.http import JsonResponse
    
    if request.method == 'GET' and request.is_ajax():
        email = request.GET.get('email', '').strip().lower()
        if email:
            exists = User.objects.filter(email__iexact=email).exists()
            return JsonResponse({'exists': exists})
    return JsonResponse({'error': 'Invalid request'}, status=400)