from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Address, UserProfile

User = get_user_model()


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=80, required=True)
    last_name = forms.CharField(max_length=80, required=False)
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=20, required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email'].strip().lower()
        user.first_name = self.cleaned_data['first_name'].strip()
        user.last_name = self.cleaned_data['last_name'].strip()
        if commit:
            user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.phone = self.cleaned_data.get('phone', '').strip()
            profile.save(update_fields=['phone'])
        return user


class ProfileUpdateForm(forms.Form):
    first_name = forms.CharField(max_length=80, required=True)
    last_name = forms.CharField(max_length=80, required=False)
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=20, required=False)
    newsletter_subscribed = forms.BooleanField(required=False)


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ('label', 'full_name', 'phone', 'address_line1', 'address_line2', 'city', 'state', 'pin_code', 'is_default')
        widgets = {
            'pin_code': forms.TextInput(attrs={'maxlength': 6, 'pattern': '[0-9]{6}', 'placeholder': '6-digit PIN'}),
        }
