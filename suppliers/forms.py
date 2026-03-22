# suppliers/forms.py
from django import forms
from .models import (
    SupplierProfile, 
    SupplierProduct, 
    SupplierWithdrawal  # ✅ Add this import
)
from products.models import Category


class SupplierApplicationForm(forms.ModelForm):
    """Form for supplier application"""
    
    confirm_terms = forms.BooleanField(
        required=True,
        label="I agree to the terms and conditions",
        error_messages={'required': 'You must agree to the terms and conditions'}
    )
    
    class Meta:
        model = SupplierProfile
        fields = [
            'business_name', 'business_registration', 'tax_id',
            'phone', 'address', 'city', 'country', 'website', 'description',
            'business_license', 'id_document'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'address': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'business_name': forms.TextInput(attrs={'class': 'form-control'}),
            'business_registration': forms.TextInput(attrs={'class': 'form-control'}),
            'tax_id': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'website': forms.URLInput(attrs={'class': 'form-control'}),
        }
    
    def clean_business_name(self):
        business_name = self.cleaned_data.get('business_name')
        if SupplierProfile.objects.filter(business_name__iexact=business_name).exists():
            raise forms.ValidationError("This business name is already registered.")
        return business_name


class SupplierProductForm(forms.ModelForm):
    """Form for suppliers to add products"""
    
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        required=True,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    description = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 5, 'class': 'form-control'})
    )
    image_url = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={'class': 'form-control'})
    )
    price = forms.DecimalField(
        max_digits=10, 
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    stock = forms.IntegerField(
        min_value=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = SupplierProduct
        fields = []  # We're handling fields manually above
    
    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price <= 0:
            raise forms.ValidationError("Price must be greater than 0.")
        return price


class WithdrawalRequestForm(forms.ModelForm):
    """Form for withdrawal requests"""
    
    class Meta:
        model = SupplierWithdrawal
        fields = ['amount', 'payment_method', 'account_details']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control', 
                'step': '0.01',
                'min': '10.00'
            }),
            'payment_method': forms.Select(attrs={'class': 'form-control'}),
            'account_details': forms.Textarea(attrs={
                'rows': 3, 
                'class': 'form-control', 
                'placeholder': 'Enter your bank account number or mobile money number'
            }),
        }
    
    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount <= 0:
            raise forms.ValidationError("Amount must be greater than 0.")
        if amount < 10:
            raise forms.ValidationError("Minimum withdrawal amount is $10.00.")
        return amount