from django import forms
from django.contrib.auth.models import User
from .models import UserProfile


class UserBasicForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

    widgets = {
        "first_name": forms.TextInput(attrs={"class": "inp", "placeholder": "First name"}),
        "last_name": forms.TextInput(attrs={"class": "inp", "placeholder": "Last name"}),
        "email": forms.EmailInput(attrs={"class": "inp", "placeholder": "Email"}),
    }


class ProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ["interested_movies", "age", "address", "photo"]

        widgets = {
            "interested_movies": forms.TextInput(attrs={"class": "inp", "placeholder": "e.g. action, comedy, thriller"}),
            "age": forms.NumberInput(attrs={"class": "inp", "placeholder": "Age"}),
            "address": forms.TextInput(attrs={"class": "inp", "placeholder": "Address"}),
        }