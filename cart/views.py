from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django import forms
import json
from products.models import Product
from orders.models import Order, OrderItem
from .models import Cart, CartItem


# =========================================================
# Checkout Form
# =========================================================

class CheckoutForm(forms.Form):
    full_name = forms.CharField(
        max_length=255, 
        required=True, 
        widget=forms.TextInput(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter your full name'
        })
    )
    email = forms.EmailField(
        required=True, 
        widget=forms.EmailInput(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter your email'
        })
    )
    phone = forms.CharField(
        max_length=50, 
        required=True, 
        widget=forms.TextInput(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter your phone number'
        })
    )
    address = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter your street address',
            'rows': 3
        }), 
        required=True
    )
    city = forms.CharField(
        max_length=100, 
        required=True, 
        widget=forms.TextInput(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter your city'
        })
    )
    postal_code = forms.CharField(
        max_length=20, 
        required=True, 
        widget=forms.TextInput(attrs={
            'class': 'form-control', 
            'placeholder': 'Enter your postal code'
        })
    )
    notes = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control', 
            'placeholder': 'Any special instructions? (optional)',
            'rows': 2
        }), 
        required=False
    )


# =========================================================
# Cart Helper Functions
# =========================================================

def get_or_create_cart(request):
    """
    Get existing cart or create a new one for the current user/session.
    Handles both authenticated and anonymous users.
    """
    if request.user.is_authenticated:
        # Get or create cart for authenticated user
        cart, created = Cart.objects.get_or_create(
            user=request.user,
            defaults={'session_id': None}
        )
        
        # Check if user had a session cart before login and merge it
        session_cart_id = request.session.get('cart_id')
        if session_cart_id:
            try:
                session_cart = Cart.objects.get(id=session_cart_id, user__isnull=True)
                # Merge session cart items into user cart
                for item in session_cart.items.all():
                    cart_item, item_created = CartItem.objects.get_or_create(
                        cart=cart,
                        product=item.product,
                        defaults={'quantity': item.quantity}
                    )
                    if not item_created:
                        # Update quantity if item already exists
                        cart_item.quantity += item.quantity
                        cart_item.save()
                # Delete the session cart
                session_cart.delete()
                # Clear cart_id from session
                if 'cart_id' in request.session:
                    del request.session['cart_id']
            except Cart.DoesNotExist:
                pass
    else:
        # For anonymous users, use session-based cart
        if not request.session.session_key:
            request.session.save()
        
        cart_id = request.session.get('cart_id')
        if cart_id:
            try:
                cart = Cart.objects.get(id=cart_id, user__isnull=True)
            except Cart.DoesNotExist:
                cart = Cart.objects.create(user=None, session_id=request.session.session_key)
                request.session['cart_id'] = cart.id
        else:
            cart = Cart.objects.create(user=None, session_id=request.session.session_key)
            request.session['cart_id'] = cart.id
    
    return cart


# =========================================================
# AJAX Cart Endpoints
# =========================================================

@require_POST
def cart_update_ajax(request):
    """AJAX endpoint to update cart and return new count"""
    try:
        data = json.loads(request.body)
        action = data.get('action')
        product_id = data.get('product_id')
        quantity = data.get('quantity', 1)
        item_id = data.get('item_id')
        
        cart = get_or_create_cart(request)
        response_data = {'success': True}
        
        if action == 'add':
            product = get_object_or_404(Product, id=product_id, is_available=True)
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart,
                product=product,
                defaults={'quantity': 0}
            )
            new_quantity = cart_item.quantity + quantity
            if new_quantity <= product.stock:
                cart_item.quantity = new_quantity
                cart_item.save()
                response_data['message'] = f'Added {quantity} × {product.name} to cart'
                response_data['item_id'] = cart_item.id
            else:
                response_data = {
                    'success': False, 
                    'error': f'Only {product.stock} items available. You already have {cart_item.quantity} in your cart.'
                }
        
        elif action == 'update' and item_id:
            cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
            if quantity <= 0:
                product_name = cart_item.product.name
                cart_item.delete()
                response_data['message'] = f'Removed {product_name} from cart'
            elif quantity <= cart_item.product.stock:
                cart_item.quantity = quantity
                cart_item.save()
                response_data['message'] = 'Cart updated successfully'
            else:
                response_data = {
                    'success': False, 
                    'error': f'Only {cart_item.product.stock} items available for {cart_item.product.name}'
                }
        
        elif action == 'remove' and item_id:
            cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
            product_name = cart_item.product.name
            cart_item.delete()
            response_data['message'] = f'Removed {product_name} from cart'
        
        elif action == 'clear':
            cart.items.all().delete()
            response_data['message'] = 'Cart cleared successfully'
        
        # Get updated cart count and total
        response_data['cart_count'] = cart.item_count
        response_data['cart_total'] = str(cart.total)
        
        return JsonResponse(response_data)
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
    except Product.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Product not found'}, status=404)
    except CartItem.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Cart item not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def cart_count(request):
    """Return just the cart count as JSON"""
    try:
        cart = get_or_create_cart(request)
        return JsonResponse({'count': cart.item_count})
    except Exception as e:
        return JsonResponse({'count': 0, 'error': str(e)}, status=500)


# =========================================================
# Cart Views (Regular - Fallback for non-AJAX)
# =========================================================

def cart_detail(request):
    """Display cart contents and totals."""
    cart = get_or_create_cart(request)
    items = cart.items.select_related('product').all()
    
    # Add available stock info to each item
    for item in items:
        item.available_stock = max(item.product.stock - item.quantity, 0)
    
    context = {
        'cart': cart,
        'items': items,
        'grand_total': cart.total,
        'item_count': cart.item_count,
    }
    return render(request, 'cart/detail.html', context)


def cart_add(request, product_id):
    """Add item to cart (fallback for non-AJAX)."""
    if request.method != 'POST':
        return redirect('products:product_detail', id=product_id)
    
    product = get_object_or_404(Product, id=product_id, is_available=True)
    
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        quantity = 1
    
    if quantity <= 0:
        messages.error(request, "Quantity must be at least 1.")
        return redirect(request.META.get('HTTP_REFERER', 'products:product_detail'))
    
    cart = get_or_create_cart(request)
    
    # Check if product already in cart
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={'quantity': 0}
    )
    
    new_quantity = cart_item.quantity + quantity
    
    # Check stock availability
    if new_quantity > product.stock:
        messages.error(
            request, 
            f"Only {product.stock} items available for {product.name}. "
            f"You already have {cart_item.quantity} in your cart."
        )
        return redirect(request.META.get('HTTP_REFERER', 'products:product_detail'))
    
    # Update quantity
    cart_item.quantity = new_quantity
    cart_item.save()
    
    messages.success(request, f"Added {quantity} × {product.name} to your cart 🛒.")
    
    # Redirect back to the page they came from
    return redirect(request.META.get('HTTP_REFERER', 'products:home'))


def cart_update(request, item_id):
    """Update cart item quantity (fallback for non-AJAX)."""
    if request.method != 'POST':
        return redirect('cart:detail')
    
    cart_item = get_object_or_404(CartItem, id=item_id)
    cart = get_or_create_cart(request)
    
    # Security: Ensure item belongs to current user's cart
    if cart_item.cart != cart:
        messages.error(request, "Invalid cart item.")
        return redirect('cart:detail')
    
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        quantity = 1
    
    if quantity <= 0:
        product_name = cart_item.product.name
        cart_item.delete()
        messages.success(request, f"Removed {product_name} from cart.")
        return redirect('cart:detail')
    
    # Check stock availability
    if quantity > cart_item.product.stock:
        messages.error(
            request, 
            f"Only {cart_item.product.stock} items available for {cart_item.product.name}."
        )
        return redirect('cart:detail')
    
    # Update quantity
    cart_item.quantity = quantity
    cart_item.save()
    
    messages.success(request, f"Updated {cart_item.product.name} quantity to {quantity}.")
    return redirect('cart:detail')


def cart_remove(request, item_id):
    """Remove item from cart (fallback for non-AJAX)."""
    if request.method != 'POST':
        return redirect('cart:detail')
    
    cart_item = get_object_or_404(CartItem, id=item_id)
    cart = get_or_create_cart(request)
    
    # Security: Ensure item belongs to current user's cart
    if cart_item.cart != cart:
        messages.error(request, "Invalid cart item.")
        return redirect('cart:detail')
    
    product_name = cart_item.product.name
    cart_item.delete()
    messages.success(request, f"Removed {product_name} from cart.")
    
    return redirect('cart:detail')


def cart_clear(request):
    """Clear all items from cart (fallback for non-AJAX)."""
    if request.method != 'POST':
        return redirect('cart:detail')
    
    cart = get_or_create_cart(request)
    cart.items.all().delete()
    messages.success(request, "Cart cleared.")
    
    return redirect('cart:detail')


# =========================================================
# Checkout Form View (NEW)
# =========================================================

@login_required
def checkout_form(request):
    """Display checkout form for customer details"""
    cart = get_or_create_cart(request)
    
    if cart.is_empty:
        messages.info(request, "Your cart is empty.")
        return redirect('products:home')
    
    # Get cart items
    cart_items = cart.items.select_related('product').all()
    
    # Calculate total
    grand_total = cart.total
    
    # Pre-fill form with user data if available
    initial_data = {}
    if request.user.is_authenticated:
        initial_data = {
            'full_name': f"{request.user.first_name} {request.user.last_name}".strip(),
            'email': request.user.email,
        }
        # Try to get from profile if exists
        if hasattr(request.user, 'profile'):
            profile = request.user.profile
            if profile.phone_number:
                initial_data['phone'] = profile.phone_number
            if profile.address:
                initial_data['address'] = profile.address
    
    form = CheckoutForm(initial=initial_data)
    
    context = {
        'cart': cart,
        'items': cart_items,
        'grand_total': grand_total,
        'form': form,
    }
    return render(request, 'cart/checkout_form.html', context)


# =========================================================
# Process Checkout View (NEW - replaces old cart_checkout)
# =========================================================

@login_required
@transaction.atomic
def process_checkout(request):
    """Process the checkout form and create order"""
    if request.method != 'POST':
        return redirect('cart:detail')
    
    form = CheckoutForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please correct the errors below.")
        return render(request, 'cart/checkout_form.html', {'form': form})
    
    cart = get_or_create_cart(request)
    
    if cart.is_empty:
        messages.info(request, "Your cart is empty.")
        return redirect('products:home')
    
    # Get all cart items with product details
    cart_items = cart.items.select_related('product').all()
    
    # Check stock availability for all items
    insufficient_stock = []
    for item in cart_items:
        if item.quantity > item.product.stock:
            insufficient_stock.append({
                'product': item.product,
                'requested': item.quantity,
                'available': item.product.stock
            })
    
    if insufficient_stock:
        for issue in insufficient_stock:
            messages.error(
                request,
                f"{issue['product'].name}: requested {issue['requested']}, "
                f"available {issue['available']}"
            )
        return redirect('cart:detail')
    
    # Lock products and update stock
    product_ids = [item.product.id for item in cart_items]
    products = Product.objects.select_for_update().filter(id__in=product_ids)
    
    # Create Order
    order = Order.objects.create(
        user=request.user,
        full_name=form.cleaned_data['full_name'],
        email=form.cleaned_data['email'],
        phone=form.cleaned_data['phone'],
        shipping_address=f"{form.cleaned_data['address']}, {form.cleaned_data['city']} - {form.cleaned_data['postal_code']}",
        note=form.cleaned_data.get('notes', ''),
        total=cart.total,
        status='pending'
    )
    
    # Create OrderItems and update stock
    for product in products:
        # Find matching cart item
        cart_item = next(
            (item for item in cart_items if item.product.id == product.id),
            None
        )
        if cart_item:
            # Create order item
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                unit_price=product.price,
                quantity=cart_item.quantity,
                line_total=product.price * cart_item.quantity
            )
            
            # Update stock
            product.stock -= cart_item.quantity
            if product.stock <= 0:
                product.is_available = False
            product.save()
    
    # Clear the cart
    cart.items.all().delete()
    
    messages.success(
        request,
        f"✅ Order #{order.id} placed successfully! Thank you for your purchase! 💳🧾"
    )
    
    return redirect('payments:select_method', order_id=order.id)


# =========================================================
# Cart Summary (for header/navigation)
# =========================================================

def cart_summary(request):
    """Return cart summary for header/navigation."""
    cart = get_or_create_cart(request)
    return render(request, 'cart/summary.html', {
        'item_count': cart.item_count,
        'total': cart.total,
    })