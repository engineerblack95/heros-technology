# orders/utils/email_utils.py
from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from django.utils.html import strip_tags
import logging

logger = logging.getLogger(__name__)

class OrderEmailSender:
    """Handle all order-related email notifications"""
    
    @staticmethod
    def send_order_confirmation(order):
        """Send order confirmation email to customer"""
        try:
            subject = f"Order Confirmation - #{order.id} - Heros Technology Ltd"
            context = {
                'order': order,
                'user': order.user,
                'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000'),
                'year': order.created_at.year,
                'company_name': 'Heros Technology Ltd',
                'company_email': 'info@herostech.com',
                'company_phone': '+250 786 844 104',
            }
            
            # Render HTML and plain text versions
            html_content = render_to_string('orders/emails/order_confirmation.html', context)
            text_content = strip_tags(html_content)
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@herostech.com'),
                to=[order.email or order.user.email],
            )
            email.attach_alternative(html_content, "text/html")
            email.send()
            
            logger.info(f"Order confirmation email sent for order #{order.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send order confirmation email: {str(e)}")
            return False
    
    @staticmethod
    def send_payment_confirmation(order):
        """Send payment confirmation email after successful payment"""
        try:
            subject = f"Payment Confirmed - Order #{order.id} - Heros Technology Ltd"
            context = {
                'order': order,
                'user': order.user,
                'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000'),
                'year': order.created_at.year,
                'company_name': 'Heros Technology Ltd',
                'company_email': 'info@herostech.com',
                'company_phone': '+250 786 844 104',
            }
            
            html_content = render_to_string('orders/emails/payment_confirmation.html', context)
            text_content = strip_tags(html_content)
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@herostech.com'),
                to=[order.email or order.user.email],
            )
            email.attach_alternative(html_content, "text/html")
            email.send()
            
            logger.info(f"Payment confirmation email sent for order #{order.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send payment confirmation email: {str(e)}")
            return False
    
    @staticmethod
    def send_order_status_update(order):
        """Send email when order status changes"""
        try:
            status_messages = {
                'pending': "Your order has been received and is pending confirmation",
                'processing': "Your order is now being processed and prepared for shipment",
                'paid': "Your payment has been confirmed and your order is being processed",
                'shipped': "Great news! Your order has been shipped and is on its way!",
                'delivered': "Your order has been delivered. We hope you enjoy your purchase!",
                'cancelled': "Your order has been cancelled. If you have questions, please contact us."
            }
            
            subject = f"Order Status Update - #{order.id} - Heros Technology Ltd"
            context = {
                'order': order,
                'user': order.user,
                'status_message': status_messages.get(order.status, f'Your order status has been updated to {order.get_status_display()}'),
                'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000'),
                'year': order.created_at.year,
                'company_name': 'Heros Technology Ltd',
                'company_email': 'info@herostech.com',
                'company_phone': '+250 786 844 104',
            }
            
            html_content = render_to_string('orders/emails/status_update.html', context)
            text_content = strip_tags(html_content)
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@herostech.com'),
                to=[order.email or order.user.email],
            )
            email.attach_alternative(html_content, "text/html")
            email.send()
            
            logger.info(f"Status update email sent for order #{order.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send status update email: {str(e)}")
            return False
    
    @staticmethod
    def send_admin_notification(order):
        """Send notification to admin about new order"""
        try:
            # Get admin email from settings or use a default
            admin_email = getattr(settings, 'ADMIN_EMAIL', 'admin@herostech.com')
            
            subject = f"🛍️ New Order Received - #{order.id} - Heros Technology Ltd"
            context = {
                'order': order,
                'admin_url': f"{getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000')}/admin/orders/order/{order.id}/change/",
                'year': order.created_at.year,
                'company_name': 'Heros Technology Ltd',
            }
            
            html_content = render_to_string('orders/emails/admin_notification.html', context)
            text_content = strip_tags(html_content)
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@herostech.com'),
                to=[admin_email],
            )
            email.attach_alternative(html_content, "text/html")
            email.send()
            
            logger.info(f"Admin notification sent for order #{order.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send admin notification: {str(e)}")
            return False
    
    @staticmethod
    def send_order_items_summary(order):
        """Send order items summary email (for internal use)"""
        try:
            subject = f"Order #{order.id} - Items Summary"
            items_list = []
            for item in order.items.all():
                items_list.append(f"- {item.product_name} x{item.quantity} = ${item.line_total}")
            
            items_text = "\n".join(items_list)
            message = f"""
Order #{order.id} Items:
{items_text}
Total: ${order.total}

Customer: {order.full_name}
Email: {order.email}
Phone: {order.phone}
"""
            send_mail(
                subject=subject,
                message=message,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@herostech.com'),
                recipient_list=[getattr(settings, 'ADMIN_EMAIL', 'admin@herostech.com')],
                fail_silently=False,
            )
            return True
        except Exception as e:
            logger.error(f"Failed to send items summary: {str(e)}")
            return False