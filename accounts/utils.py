# accounts/utils.py
import random
import logging
from django.utils import timezone
from datetime import timedelta
from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from .models import OTPCode
from django.urls import reverse

# Set up logger
logger = logging.getLogger(__name__)

def generate_numeric_otp(length=6):
    """Generate a random numeric OTP of specified length"""
    return ''.join(str(random.randint(0, 9)) for _ in range(length))

def create_and_send_otp(email, user=None, via='email'):
    """
    Create an OTP and send it to the user via email with professional HTML template.
    
    Args:
        email (str): Recipient email address
        user (User): User object (optional but recommended)
        via (str): Delivery method (currently only 'email')
    
    Returns:
        OTPCode: The created OTP object
    """
    try:
        # Generate OTP code
        code = generate_numeric_otp(6)
        valid_for_minutes = 10
        
        # Create OTP record in database
        otp = OTPCode.objects.create(
            email=email,
            user=user,
            code=code,
            valid_until=timezone.now() + timedelta(minutes=valid_for_minutes)
        )
        
        # Get user name for personalization
        user_name = ""
        if user:
            user_name = user.get_full_name() or user.username
        
        # Get site URL from settings
        site_url = getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000')
        
        # Professional HTML email template
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Your OTP Code - Heros Technology Ltd</title>
    <style>
        /* Reset styles */
        body {{
            margin: 0;
            padding: 0;
            font-family: 'Segoe UI', 'Arial', sans-serif;
            background-color: #f4f6f8;
            color: #333333;
        }}
        
        /* Container */
        .email-container {{
            max-width: 600px;
            margin: 0 auto;
            background-color: #ffffff;
            border-radius: 16px;
            overflow: hidden;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
        }}
        
        /* Header */
        .email-header {{
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            padding: 40px 30px;
            text-align: center;
        }}
        
        .logo {{
            max-width: 150px;
            height: auto;
            margin-bottom: 20px;
        }}
        
        .email-header h1 {{
            color: #ffffff;
            margin: 0;
            font-size: 28px;
            font-weight: 600;
            letter-spacing: 0.5px;
        }}
        
        .email-header p {{
            color: rgba(255, 255, 255, 0.9);
            margin: 10px 0 0;
            font-size: 16px;
        }}
        
        /* Content */
        .email-content {{
            padding: 40px 30px;
        }}
        
        /* Greeting */
        .greeting {{
            font-size: 18px;
            margin-bottom: 20px;
            color: #333;
        }}
        
        .greeting strong {{
            color: #28a745;
        }}
        
        /* OTP Box */
        .otp-box {{
            background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
            border-radius: 12px;
            padding: 30px;
            text-align: center;
            margin: 30px 0;
            border: 1px solid #e0e0e0;
        }}
        
        .otp-code {{
            font-size: 48px;
            font-weight: bold;
            color: #28a745;
            background-color: #ffffff;
            padding: 20px 30px;
            border-radius: 12px;
            letter-spacing: 10px;
            display: inline-block;
            font-family: 'Courier New', monospace;
            border: 2px solid #28a745;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
        }}
        
        .otp-expiry {{
            margin-top: 15px;
            font-size: 14px;
            color: #6c757d;
        }}
        
        /* Info Text */
        .info-text {{
            background-color: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
            border-left: 4px solid #28a745;
        }}
        
        .info-text p {{
            margin: 0 0 10px;
            line-height: 1.6;
        }}
        
        .info-text p:last-child {{
            margin-bottom: 0;
        }}
        
        /* Button */
        .button {{
            display: inline-block;
            background-color: #28a745;
            color: #ffffff !important;
            text-decoration: none;
            padding: 14px 30px;
            border-radius: 50px;
            font-weight: 600;
            margin: 20px 0;
            transition: background-color 0.3s ease;
        }}
        
        .button:hover {{
            background-color: #1e7e34;
        }}
        
        /* Footer */
        .email-footer {{
            background-color: #f8f9fa;
            padding: 30px;
            text-align: center;
            color: #6c757d;
            font-size: 14px;
            border-top: 1px solid #e9ecef;
        }}
        
        .footer-links {{
            margin: 15px 0;
        }}
        
        .footer-links a {{
            color: #28a745;
            text-decoration: none;
            margin: 0 10px;
        }}
        
        .footer-links a:hover {{
            text-decoration: underline;
        }}
        
        .social-links {{
            margin: 20px 0;
        }}
        
        .social-links a {{
            display: inline-block;
            width: 36px;
            height: 36px;
            background-color: #28a745;
            color: white;
            text-align: center;
            line-height: 36px;
            border-radius: 50%;
            margin: 0 5px;
            text-decoration: none;
            transition: transform 0.3s ease;
        }}
        
        .social-links a:hover {{
            transform: translateY(-3px);
        }}
        
        /* Responsive */
        @media (max-width: 600px) {{
            .email-content {{
                padding: 30px 20px;
            }}
            
            .otp-code {{
                font-size: 32px;
                letter-spacing: 5px;
                padding: 15px 20px;
            }}
            
            .email-header {{
                padding: 30px 20px;
            }}
            
            .email-header h1 {{
                font-size: 24px;
            }}
        }}
    </style>
</head>
<body>
    <div style="padding: 20px; background-color: #f4f6f8;">
        <div class="email-container">
            <!-- Header with Logo -->
            <div class="email-header">
                <img src="{site_url}/static/images/heros-image.png" alt="Heros Technology Ltd" class="logo" style="max-width: 150px;">
                <h1>Secure Login Code</h1>
                <p>Your one-time password for Heros Technology Ltd</p>
            </div>
            
            <!-- Content -->
            <div class="email-content">
                <div class="greeting">
                    Hello <strong>{user_name if user_name else 'Valued Customer'}</strong>,
                </div>
                
                <p>We received a request to log in to your Heros Technology Ltd account. Use the verification code below to complete your login.</p>
                
                <!-- OTP Box -->
                <div class="otp-box">
                    <div class="otp-code">{code}</div>
                    <div class="otp-expiry">
                        ⏰ This code will expire in <strong>{valid_for_minutes} minutes</strong>
                    </div>
                </div>
                
                <div class="info-text">
                    <p><strong>⚠️ Security Tip:</strong> Never share this code with anyone. Heros Technology Ltd will never ask for your OTP via phone or email.</p>
                    <p>If you didn't request this code, you can safely ignore this email. Someone else might have entered your email by mistake.</p>
                </div>
                
                <div style="text-align: center;">
                    <a href="{site_url}{reverse('accounts:otp_verify')}" class="button">
                        🔐 Verify Now
                    </a>
                </div>
                
                <p style="text-align: center; font-size: 14px; color: #6c757d; margin-top: 20px;">
                    Or copy and paste this link: <br>
                    <a href="{site_url}{reverse('accounts:otp_verify')}" style="color: #28a745;">{site_url}{reverse('accounts:otp_verify')}</a>
                </p>
            </div>
            
            <!-- Footer -->
            <div class="email-footer">
                <div class="footer-links">
                    <a href="{site_url}">Home</a> •
                    <a href="{site_url}{reverse('pages:about')}">About Us</a> •
                    <a href="{site_url}{reverse('pages:contact')}">Contact</a> •
                    <a href="#">Privacy Policy</a>
                </div>
                
                <div class="social-links">
                    <a href="#">f</a>
                    <a href="#">🐦</a>
                    <a href="#">📷</a>
                    <a href="#">💼</a>
                </div>
                
                <p style="margin: 10px 0;">
                    <strong>Heros Technology Ltd</strong><br>
                    Kigali, Rwanda<br>
                    <a href="mailto:info@herostech.com" style="color: #28a745;">info@herostech.com</a> | +250 786 844 104
                </p>
                
                <p style="font-size: 12px; margin-top: 20px;">
                    © {timezone.now().year} Heros Technology Ltd. All rights reserved.<br>
                    This is an automated message, please do not reply.
                </p>
            </div>
        </div>
    </div>
</body>
</html>
"""
        
        # Plain text fallback version
        text_content = f"""
Hello {user_name if user_name else 'Valued Customer'},

Your one-time login code is: {code}

This code will expire in {valid_for_minutes} minutes.

Security Tip: Never share this code with anyone. Heros Technology Ltd will never ask for your OTP via phone or email.

If you didn't request this code, please ignore this email.

Visit: {site_url}{reverse('accounts:otp_verify')}

---
Heros Technology Ltd
Kigali, Rwanda
info@herostech.com | +250 786 844 104
"""
        
        # Send email using EmailMultiAlternatives for better HTML support
        from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@herostech.com')
        subject = "Your OTP Code - Heros Technology Ltd 🔐"
        
        email_message = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=from_email,
            to=[email],
        )
        email_message.attach_alternative(html_content, "text/html")
        email_message.send()
        
        logger.info(f"OTP sent to {email}")
        return otp
        
    except Exception as e:
        logger.error(f"Failed to send OTP to {email}: {str(e)}")
        raise  # Re-raise to handle in view