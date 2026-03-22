# orders/forms.py
from django import forms

class CheckoutForm(forms.Form):
    full_name = forms.CharField(
        max_length=255,
        label="Full name",
        widget=forms.TextInput(attrs={'placeholder': 'Full name'})
    )
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={'placeholder': 'you@example.com'})
    )
    phone = forms.CharField(max_length=50, required=False, label="Phone")
    shipping_address = forms.CharField(
        label="Shipping address",
        widget=forms.Textarea(attrs={'rows':3, 'placeholder':'Street, City, Country'})
    )
    billing_address = forms.CharField(
        label="Billing address",
        widget=forms.Textarea(attrs={'rows':3, 'placeholder':'Same as shipping or provide billing address'})
    )
    note = forms.CharField(widget=forms.Textarea(attrs={'rows':2}), required=False, label="Note (optional)")

class OrderTrackingForm(forms.Form):
    tracking_number = forms.CharField(
        label='Enter your tracking number',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'e.g. PAYMENT-TEST-000123 or 123'
        })
    )
