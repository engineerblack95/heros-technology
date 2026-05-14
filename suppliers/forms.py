# suppliers/forms.py
from django import forms
from .models import (
    SupplierProfile, 
    SupplierProduct, 
    SupplierWithdrawal
)
from products.models import Category
import os


class SupplierApplicationForm(forms.ModelForm):
    """Form for supplier application with file validation"""
    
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
    
    def clean_business_license(self):
        """Validate business license file"""
        file = self.cleaned_data.get('business_license')
        if file:
            # Check file size (max 5MB)
            if file.size > 5 * 1024 * 1024:
                raise forms.ValidationError("File size cannot exceed 5MB.")
            
            # Check file extension
            ext = os.path.splitext(file.name)[1].lower()
            valid_extensions = ['.pdf', '.jpg', '.jpeg', '.png', '.gif', '.doc', '.docx']
            if ext not in valid_extensions:
                raise forms.ValidationError(f"Unsupported file type. Allowed: {', '.join(valid_extensions)}")
        return file
    
    def clean_id_document(self):
        """Validate ID document file"""
        file = self.cleaned_data.get('id_document')
        if file:
            # Check file size (max 5MB)
            if file.size > 5 * 1024 * 1024:
                raise forms.ValidationError("File size cannot exceed 5MB.")
            
            # Check file extension
            ext = os.path.splitext(file.name)[1].lower()
            valid_extensions = ['.pdf', '.jpg', '.jpeg', '.png', '.gif', '.pdf']
            if ext not in valid_extensions:
                raise forms.ValidationError(f"Unsupported file type. Allowed: {', '.join(valid_extensions)}")
        return file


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
    image = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control'}),
        help_text="Upload product image (JPG, PNG, GIF - max 5MB)"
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
    
    def clean_image(self):
        """Validate product image file"""
        image = self.cleaned_data.get('image')
        if image:
            # Check file size (max 5MB)
            if image.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Image size cannot exceed 5MB.")
            
            # Check file extension
            ext = os.path.splitext(image.name)[1].lower()
            valid_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp']
            if ext not in valid_extensions:
                raise forms.ValidationError(f"Unsupported image type. Allowed: {', '.join(valid_extensions)}")
        return image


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