from django import forms
import uuid


class CheckoutForm(forms.Form):

    checkout_token = forms.UUIDField(
        widget=forms.HiddenInput()
    )

    full_name = forms.CharField(
        max_length=200,
        label='Full Name'
    )

    email = forms.EmailField(
        label='Email Address'
    )

    phone = forms.CharField(
        max_length=15,
        min_length=10,
        label='Phone Number'
    )

    address = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        label='Delivery Address'
    )

    city = forms.CharField(
        max_length=100,
        label='City'
    )

    state = forms.CharField(
        max_length=100,
        label='State'
    )

    postal_code = forms.CharField(
        max_length=10,
        min_length=6,
        label='PIN Code'
    )