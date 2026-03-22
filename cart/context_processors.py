from .models import Cart

def cart(request):
    """Add cart to template context"""
    cart = None
    cart_item_count = 0
    
    if request.user.is_authenticated:
        try:
            cart = Cart.objects.get(user=request.user)
            cart_item_count = cart.item_count
        except Cart.DoesNotExist:
            pass
    elif request.session.session_key:
        try:
            cart = Cart.objects.get(session_id=request.session.session_key)
            cart_item_count = cart.item_count
        except Cart.DoesNotExist:
            pass
    
    return {
        'cart': cart,
        'cart_item_count': cart_item_count,
    }