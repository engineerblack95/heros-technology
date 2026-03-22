from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.views.decorators.http import require_GET, require_POST
from .forms import OrderTrackingForm

from products.models import Product
from .models import Order, OrderItem
from .forms import CheckoutForm



# ----------------------------
# 🔧 CART UTILS
# ----------------------------
def _get_cart(session):
    """Retrieve cart data from session."""
    return session.get('cart', {})


def _clear_cart(session):
    """Empty cart after a successful order."""
    session['cart'] = {}
    session.modified = True


# ----------------------------
# 💳 CHECKOUT
# ----------------------------
@login_required
def checkout_view(request):
    """
    Handle the checkout process safely.
    Uses a DB transaction to ensure consistency.
    """
    cart = _get_cart(request.session)
    if not cart:
        messages.info(request, "Your cart is empty.")
        return redirect('products:home')

    product_ids = [int(pid) for pid in cart.keys()]
    products = Product.objects.filter(id__in=product_ids)

    # ---------- GET: Show cart summary + checkout form ----------
    if request.method == "GET":
        form_initial = {
            'full_name': f"{request.user.first_name} {request.user.last_name}".strip() or None,
            'email': request.user.email or None,
        }
        form = CheckoutForm(initial=form_initial)

        items, grand_total = [], Decimal('0.00')
        for p in products:
            qty = int(cart[str(p.id)])
            line_total = p.price * qty
            grand_total += line_total
            items.append({'product': p, 'qty': qty, 'line_total': line_total})

        return render(request, 'orders/checkout.html', {
            'form': form,
            'items': items,
            'grand_total': grand_total,
        })

    # ---------- POST: Process checkout and create order ----------
    form = CheckoutForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please correct the form errors.")
        return render(request, 'orders/checkout.html', {'form': form})

    with transaction.atomic():
        products = Product.objects.select_for_update().filter(id__in=product_ids)

        # ✅ Check stock availability
        insufficient = []
        for p in products:
            qty = int(cart.get(str(p.id), 0))
            if qty <= 0 or qty > p.stock:
                insufficient.append((p, p.stock, qty))

        if insufficient:
            msg_lines = [
                f"{p.name}: requested {requested}, available {stock}"
                for p, stock, requested in insufficient
            ]
            messages.error(request, "Some items are unavailable: " + "; ".join(msg_lines))
            return redirect('products:cart_detail')

        # ✅ Create order
        order = Order.objects.create(
            user=request.user,
            status=Order.STATUS_PENDING,
            total=Decimal('0.00'),
            full_name=form.cleaned_data['full_name'],
            email=form.cleaned_data['email'],
            phone=form.cleaned_data.get('phone'),
            shipping_address=form.cleaned_data['shipping_address'],
            billing_address=form.cleaned_data['billing_address'],
            note=form.cleaned_data.get('note', ''),
        )

        total = Decimal('0.00')
        for p in products:
            qty = int(cart[str(p.id)])
            line_total = p.price * qty
            OrderItem.objects.create(
                order=order,
                product=p,
                product_name=p.name,
                unit_price=p.price,
                quantity=qty,
                line_total=line_total,
            )
            total += line_total

            # Deduct stock
            p.stock -= qty
            if p.stock <= 0:
                p.is_available = False
            p.save()

        # ✅ Finalize order
        order.total = total
        order.payment_reference = f"PAYMENT-TEST-{order.id:06d}"
        order.status = Order.STATUS_PAID  # Simulated payment success
        order.save()

        # Clear the cart
        _clear_cart(request.session)

    # ---------- ✉️ Send Confirmation Email ----------
    try:
        subject = f"Order Confirmation - #{order.id}"
        context = {'order': order, 'user': request.user}
        message = render_to_string('orders/email/order_confirmation.txt', context)
        html_message = render_to_string('orders/email/order_confirmation.html', context)

        send_mail(
            subject,
            message,
            getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@eshop.local'),
            [order.email or request.user.email],
            fail_silently=False,
            html_message=html_message,
        )
    except Exception:
        messages.warning(request, "Order placed, but confirmation email failed to send.")

    messages.success(request, f"Checkout successful! Order #{order.id}")
    return redirect('orders:payment_success', order_id=order.id)


# ----------------------------
# ✅ PAYMENT SUCCESS PAGE
# ----------------------------
@login_required
def payment_success(request, order_id):
    """
    Display payment success message and summary.
    """
    if request.user.is_staff:
        order = get_object_or_404(Order, id=order_id)
    else:
        order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'orders/payment_success.html', {'order': order})


# ----------------------------
# 📦 ORDER CONFIRMATION
# ----------------------------
@login_required
def order_confirmation(request, order_id):
    """Display order confirmation page after successful checkout"""
    if request.user.is_staff:
        order = get_object_or_404(Order, id=order_id)
    else:
        order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'orders/order_confirmation.html', {'order': order})


# ----------------------------
# 📜 USER ORDER HISTORY
# ----------------------------
@login_required
def order_list_view(request):
    """Show order history - admins see all, users see their own"""
    if request.user.is_staff:
        orders = Order.objects.all().order_by('-created_at')
        messages.info(request, "You are viewing all orders as an administrator.")
    else:
        orders = Order.objects.filter(user=request.user).order_by('-created_at')
    
    return render(request, 'orders/order_list.html', {'orders': orders})


@login_required
def my_orders_view(request):
    """Show all orders for the logged-in user."""
    orders = (
        Order.objects.filter(user=request.user)
        .select_related('user')
        .prefetch_related('items__product')
        .order_by('-created_at')
    )
    return render(request, 'orders/my_orders.html', {'orders': orders})


# ----------------------------
# 🔍 ORDER DETAIL PAGE (UPDATED)
# ----------------------------
@login_required
def order_detail_view(request, order_id):
    """Show detailed info for a specific order.
    - Admins can view any order
    - Regular users can only view their own orders
    """
    # Check if user is admin/staff
    if request.user.is_staff:
        # Admins can see any order
        order = get_object_or_404(Order, id=order_id)
        # Add admin notification
        messages.info(request, f"You are viewing order #{order_id} as an administrator. This order belongs to {order.user.username}.")
    else:
        # Regular users can only see their own orders
        order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Get order items
    items = order.items.all()
    
    context = {
        'order': order,
        'items': items,
        'is_admin': request.user.is_staff,  # Pass to template
    }
    
    return render(request, 'orders/order_detail.html', context)


@require_GET
def track_order_view(request):
    """
    Public page where user enters a tracking number to lookup order status.
    """
    q = request.GET.get('q', '').strip()
    order = None
    msg = None
    if q:
        try:
            order = Order.objects.get(tracking_number__iexact=q)
        except Order.DoesNotExist:
            msg = "Tracking number not found. Please check and try again."
    return render(request, 'orders/track.html', {'order': order, 'query': q, 'msg': msg})


def track_order_view(request):
    """
    Public order tracking page.
    Users enter a tracking number (payment_reference or order id).
    If logged-in user owns the order: show full details.
    If anonymous (or not owner) and order found: show safe info (status, items, totals) but not buyer personal data.
    """
    form = None
    order = None
    safe = False  # whether to show limited (safe) info to anonymous/non-owner
    
    if request.method == "POST":
        form = OrderTrackingForm(request.POST)
        if form.is_valid():
            tracking = form.cleaned_data['tracking_number'].strip()
            # 1) Try payment_reference match (case-sensitive or insensitive)
            order = Order.objects.filter(payment_reference__iexact=tracking).prefetch_related('items__product').first()
            # 2) fallback: allow numeric order id (user might enter the id)
            if not order:
                if tracking.isdigit():
                    order = Order.objects.filter(id=int(tracking)).prefetch_related('items__product').first()

            if not order:
                # not found
                form.add_error('tracking_number', "No order found with that tracking number.")
            else:
                # determine visibility
                if request.user.is_authenticated:
                    if order.user == request.user or request.user.is_staff:
                        # owner or admin -> full details
                        safe = False
                        if request.user.is_staff and order.user != request.user:
                            messages.info(request, f"You are viewing order #{order.id} as an administrator.")
                    else:
                        # logged-in, but not the owner -> deny showing (privacy)
                        order = None
                        form.add_error('tracking_number', "Order found but you are not authorized to view it. Please log in with the owning account.")
                else:
                    # anonymous visitor: allow safe limited view (no buyer PII)
                    safe = True
    else:
        form = OrderTrackingForm()

    return render(request, 'orders/track_order.html', {
        'form': form,
        'order': order,
        'safe': safe,
    })