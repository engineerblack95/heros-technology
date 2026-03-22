from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.http import HttpResponse, JsonResponse
from django.conf import settings
from django.urls import reverse
from django.core.mail import send_mail
from django.template.loader import render_to_string
import json
from orders.models import Order
from .models import PaymentTransaction, MobileMoneyPayment
from .utils import FlutterwaveClient, verify_webhook_signature

# Initialize Flutterwave client
flutterwave = FlutterwaveClient()


@login_required
def select_payment_method(request, order_id):
    """Step 1: User selects payment method"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Check if order is already paid
    if order.payment_status == 'paid':
        messages.info(request, "This order has already been paid.")
        return redirect('orders:order_confirmation', order_id=order.id)
    
    context = {
        'order': order,
        'flutterwave_public_key': settings.FLUTTERWAVE_PUBLIC_KEY
    }
    return render(request, 'payments/select_method.html', context)


@login_required
def mobile_money_payment(request, order_id):
    """Step 2a: Process mobile money payment"""
    if request.method != 'POST':
        return redirect('payments:select_method', order_id=order_id)
    
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Get form data
    network = request.POST.get('network')
    phone_number = request.POST.get('phone_number')
    
    if not network or not phone_number:
        messages.error(request, "Please provide all required information.")
        return redirect('payments:select_method', order_id=order_id)
    
    try:
        # Initiate payment with Flutterwave
        response_data, tx_ref = flutterwave.initiate_mobile_money_payment(
            order=order,
            phone_number=phone_number,
            network=network
        )
        
        # Create transaction record
        transaction = PaymentTransaction.objects.create(
            order=order,
            user=request.user,
            tx_ref=tx_ref,
            amount=order.total,
            payment_method='mobile_money',
            phone_number=phone_number,
            network=network,
            status='pending',
            request_data=response_data
        )
        
        # Check if payment was initiated successfully
        if response_data.get('status') == 'success':
            # Store in session for verification
            request.session['pending_tx_ref'] = tx_ref
            request.session['pending_order_id'] = order.id
            
            # For mobile money, user receives prompt on their phone
            messages.success(
                request, 
                "Payment request sent! Please check your phone and enter your PIN to complete the payment."
            )
            return redirect('payments:payment_processing', tx_ref=tx_ref)
        else:
            transaction.status = 'failed'
            transaction.save()
            messages.error(
                request, 
                f"Payment initiation failed: {response_data.get('message', 'Unknown error')}"
            )
            return redirect('payments:select_method', order_id=order.id)
            
    except Exception as e:
        messages.error(request, f"An error occurred: {str(e)}")
        return redirect('payments:select_method', order_id=order.id)


@login_required
def card_payment(request, order_id):
    """Step 2b: Process card payment"""
    if request.method != 'POST':
        return redirect('payments:select_method', order_id=order_id)
    
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Get card details from form
    card_number = request.POST.get('card_number')
    cvv = request.POST.get('cvv')
    expiry_month = request.POST.get('expiry_month')
    expiry_year = request.POST.get('expiry_year')
    card_name = request.POST.get('card_name')
    
    if not all([card_number, cvv, expiry_month, expiry_year, card_name]):
        messages.error(request, "Please provide all card details.")
        return redirect('payments:select_method', order_id=order.id)
    
    try:
        card_details = {
            'number': card_number,
            'cvv': cvv,
            'expiry_month': expiry_month,
            'expiry_year': expiry_year
        }
        
        response_data, tx_ref = flutterwave.initiate_card_payment(order, card_details)
        
        # Create transaction record
        transaction = PaymentTransaction.objects.create(
            order=order,
            user=request.user,
            tx_ref=tx_ref,
            amount=order.total,
            payment_method='card',
            status='pending',
            request_data=response_data
        )
        
        if response_data.get('status') == 'success':
            data = response_data.get('data', {})
            
            # Check if 3D Secure is required
            if data.get('auth_mode') == 'avs_noauth':
                # Payment successful without 3D Secure
                return redirect('payments:verify_payment', tx_ref=tx_ref)
            elif data.get('auth_mode') == '3ds':
                # Redirect to 3D Secure page
                return redirect(data.get('redirect_url'))
            else:
                transaction.status = 'failed'
                transaction.save()
                messages.error(request, "Payment failed. Please try again.")
                return redirect('payments:select_method', order_id=order.id)
        else:
            transaction.status = 'failed'
            transaction.save()
            messages.error(request, f"Payment failed: {response_data.get('message', 'Unknown error')}")
            return redirect('payments:select_method', order_id=order.id)
            
    except Exception as e:
        messages.error(request, f"An error occurred: {str(e)}")
        return redirect('payments:select_method', order_id=order.id)


@login_required
def payment_processing(request, tx_ref):
    """Show payment processing page (for mobile money)"""
    transaction = get_object_or_404(PaymentTransaction, tx_ref=tx_ref, user=request.user)
    
    context = {
        'transaction': transaction,
        'order': transaction.order
    }
    return render(request, 'payments/payment_processing.html', context)


@login_required
def verify_payment(request, tx_ref):
    """Verify payment status"""
    transaction = get_object_or_404(PaymentTransaction, tx_ref=tx_ref, user=request.user)
    
    try:
        # Verify with Flutterwave
        result = flutterwave.verify_by_tx_ref(tx_ref)
        
        if result.get('status') == 'success':
            data = result.get('data', {})
            
            if data.get('status') == 'successful':
                # Payment successful
                transaction.status = 'successful'
                transaction.response_data = data
                transaction.save()
                
                # Update order
                order = transaction.order
                order.mark_as_paid(
                    transaction_id=data.get('id'),
                    payment_data=data
                )
                
                # Send confirmation email
                send_payment_confirmation_email(order)
                
                messages.success(request, "Payment successful! Thank you for your purchase.")
                return redirect('payments:payment_success', order_id=order.id)
            elif data.get('status') == 'pending':
                # Still pending
                return render(request, 'payments/payment_processing.html', {
                    'transaction': transaction,
                    'order': transaction.order,
                    'pending': True
                })
            else:
                # Failed
                transaction.status = 'failed'
                transaction.response_data = data
                transaction.save()
                
                transaction.order.mark_as_failed()
                
                messages.error(request, "Payment failed. Please try again.")
                return redirect('payments:select_method', order_id=transaction.order.id)
        else:
            messages.error(request, "Could not verify payment status. Please check your email for confirmation.")
            return redirect('payments:payment_processing', tx_ref=tx_ref)
            
    except Exception as e:
        messages.error(request, f"Error verifying payment: {str(e)}")
        return redirect('payments:payment_processing', tx_ref=tx_ref)


@csrf_exempt
def flutterwave_webhook(request):
    """Handle Flutterwave webhook"""
    if request.method != 'POST':
        return HttpResponse(status=405)
    
    # Verify webhook signature
    if not verify_webhook_signature(request):
        return HttpResponse(status=401)
    
    try:
        payload = json.loads(request.body)
        event = payload.get('event')
        data = payload.get('data', {})
        
        if event == 'charge.completed':
            tx_ref = data.get('tx_ref')
            transaction_id = data.get('id')
            status = data.get('status')
            
            try:
                transaction = PaymentTransaction.objects.get(tx_ref=tx_ref)
                transaction.webhook_data = payload
                transaction.save()
                
                if status == 'successful':
                    transaction.status = 'successful'
                    transaction.response_data = data
                    transaction.save()
                    
                    # Update order
                    order = transaction.order
                    order.mark_as_paid(
                        transaction_id=transaction_id,
                        payment_data=data
                    )
                    
                    # Send confirmation email
                    send_payment_confirmation_email(order)
                    
                elif status == 'failed':
                    transaction.status = 'failed'
                    transaction.response_data = data
                    transaction.save()
                    
                    transaction.order.mark_as_failed()
                    
            except PaymentTransaction.DoesNotExist:
                # Log but don't error
                pass
                
        return HttpResponse(status=200)
        
    except Exception as e:
        return HttpResponse(status=500)


@login_required
def payment_success(request, order_id):
    """Payment success page"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    if order.payment_status != 'paid':
        messages.warning(request, "Payment not yet confirmed. We'll notify you via email once confirmed.")
    
    context = {
        'order': order
    }
    return render(request, 'payments/payment_success.html', context)


@login_required
def payment_callback(request):
    """Handle Flutterwave redirect callback"""
    status = request.GET.get('status')
    tx_ref = request.GET.get('tx_ref')
    
    if not tx_ref:
        messages.error(request, "Invalid payment callback.")
        return redirect('products:home')
    
    try:
        transaction = PaymentTransaction.objects.get(tx_ref=tx_ref)
        
        if status == 'successful':
            return redirect('payments:verify_payment', tx_ref=tx_ref)
        else:
            messages.error(request, "Payment was cancelled or failed.")
            return redirect('payments:select_method', order_id=transaction.order.id)
            
    except PaymentTransaction.DoesNotExist:
        messages.error(request, "Transaction not found.")
        return redirect('products:home')


# Email utility
def send_payment_confirmation_email(order):
    """Send payment confirmation email"""
    try:
        subject = f"Payment Confirmed - Order #{order.id}"
        context = {
            'order': order,
            'user': order.user
        }
        html_message = render_to_string('payments/email/payment_confirmation.html', context)
        
        send_mail(
            subject,
            '',  # plain text version
            settings.DEFAULT_FROM_EMAIL,
            [order.email],
            html_message=html_message,
            fail_silently=False,
        )
    except Exception as e:
        # Log error but don't break the flow
        print(f"Error sending email: {e}")