import requests
import json
import hashlib
import hmac
import uuid
from django.conf import settings
from django.urls import reverse
from decimal import Decimal

class FlutterwaveClient:
    def __init__(self):
        self.secret_key = settings.FLUTTERWAVE_SECRET_KEY
        self.public_key = settings.FLUTTERWAVE_PUBLIC_KEY
        self.encryption_key = settings.FLUTTERWAVE_ENCRYPTION_KEY
        self.base_url = settings.FLUTTERWAVE_API_URL
        self.headers = {
            'Authorization': f'Bearer {self.secret_key}',
            'Content-Type': 'application/json'
        }
    
    def generate_tx_ref(self, order_id):
        """Generate unique transaction reference"""
        return f"ESHOP-{order_id}-{uuid.uuid4().hex[:10].upper()}"
    
    def initiate_mobile_money_payment(self, order, phone_number, network, tx_ref=None):
        """
        Initiate mobile money payment
        Supports MTN Rwanda, Airtel Rwanda
        """
        if not tx_ref:
            tx_ref = self.generate_tx_ref(order.id)
        
        # Determine network code for Flutterwave
        network_map = {
            'MTN': 'MTN',
            'AIRTEL': 'AIRTEL'
        }
        
        # Ensure phone number is in international format
        if phone_number.startswith('0'):
            phone_number = '250' + phone_number[1:]
        elif not phone_number.startswith('250'):
            phone_number = '250' + phone_number
        
        payload = {
            "tx_ref": tx_ref,
            "amount": str(order.total),
            "currency": "RWF",
            "phone_number": phone_number,
            "network": network_map.get(network, network),
            "email": order.email or order.user.email,
            "fullname": order.full_name,
            "redirect_url": f"{settings.SITE_URL}{reverse('payments:callback')}",
            "meta": {
                "order_id": order.id,
                "user_id": order.user.id
            }
        }
        
        response = requests.post(
            f"{self.base_url}/charges?type=mobile_money_rwanda",
            json=payload,
            headers=self.headers
        )
        
        return response.json(), tx_ref
    
    def initiate_card_payment(self, order, card_details, tx_ref=None):
        """
        Initiate card payment
        """
        if not tx_ref:
            tx_ref = self.generate_tx_ref(order.id)
        
        payload = {
            "tx_ref": tx_ref,
            "amount": str(order.total),
            "currency": "RWF",
            "card_number": card_details['number'],
            "cvv": card_details['cvv'],
            "expiry_month": card_details['expiry_month'],
            "expiry_year": card_details['expiry_year'],
            "email": order.email or order.user.email,
            "fullname": order.full_name,
            "redirect_url": f"{settings.SITE_URL}{reverse('payments:callback')}",
            "meta": {
                "order_id": order.id,
                "user_id": order.user.id
            }
        }
        
        response = requests.post(
            f"{self.base_url}/charges?type=card",
            json=payload,
            headers=self.headers
        )
        
        return response.json(), tx_ref
    
    def verify_transaction(self, transaction_id):
        """Verify transaction status"""
        response = requests.get(
            f"{self.base_url}/transactions/{transaction_id}/verify",
            headers=self.headers
        )
        return response.json()
    
    def verify_by_tx_ref(self, tx_ref):
        """Verify transaction by tx_ref"""
        response = requests.get(
            f"{self.base_url}/transactions/verify_by_reference?tx_ref={tx_ref}",
            headers=self.headers
        )
        return response.json()


def verify_webhook_signature(request):
    """Verify that webhook is from Flutterwave"""
    signature = request.headers.get('verif-hash')
    if not signature:
        return False
    
    # Compute expected hash
    expected_hash = hmac.new(
        settings.FLUTTERWAVE_WEBHOOK_SECRET.encode('utf-8'),
        request.body,
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(signature, expected_hash)