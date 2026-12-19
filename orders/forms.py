from django import forms
from .models import Order

INDIAN_STATES = [
    'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh',
    'Goa', 'Gujarat', 'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka',
    'Kerala', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram',
    'Nagaland', 'Odisha', 'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu',
    'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand', 'West Bengal',
    'Delhi', 'Chandigarh', 'Jammu and Kashmir', 'Ladakh', 'Puducherry',
]


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=120, required=True)
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=20, required=True)
    address_line1 = forms.CharField(max_length=255, required=True, label='Delivery Address')
    address_line2 = forms.CharField(max_length=255, required=False, label='Landmark / Apartment')
    city = forms.CharField(max_length=100, required=True)
    state = forms.ChoiceField(choices=[(s, s) for s in INDIAN_STATES], initial='Maharashtra')
    pin_code = forms.RegexField(regex=r'^\d{6}$', error_messages={'invalid': 'Enter a valid 6-digit Indian PIN code.'})
    customer_notes = forms.CharField(max_length=500, required=False, widget=forms.Textarea(attrs={'rows': 2}))
    payment_method = forms.ChoiceField(
        choices=[
            (Order.PAYMENT_RAZORPAY, 'Razorpay (UPI / Cards / NetBanking — Test Mode)'),
            (Order.PAYMENT_UPI, 'UPI via Razorpay (Test Mode)'),
            (Order.PAYMENT_CARD, 'Debit / Credit Card via Razorpay (Test Mode)'),
            (Order.PAYMENT_COD, 'Cash on Delivery (COD)'),
        ],
        initial=Order.PAYMENT_COD,
    )
