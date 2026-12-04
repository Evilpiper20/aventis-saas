from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import STAFF_ROLES, Job


class SignInForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "username"}),
    )

    def clean_username(self):
        return self.cleaned_data["username"].lower()


class AccountForm(UserCreationForm):
    username = forms.EmailField(
        label="Email address",
        max_length=150,
        widget=forms.EmailInput(attrs={"autocomplete": "username"}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username"]

    def clean_username(self):
        return super().clean_username().lower()

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = user.username
        if commit:
            user.save()
        return user


class CompanyForm(forms.Form):
    name = forms.CharField(max_length=100, label="Company name")
    sample = forms.BooleanField(
        required=False, label="Include a fictional shipment to explore"
    )


class InviteForm(forms.Form):
    email = forms.EmailField(max_length=150, label="Colleague’s email address")
    role = forms.ChoiceField(choices=STAFF_ROLES)

    def clean_email(self):
        return self.cleaned_data["email"].lower()


class JobForm(forms.ModelForm):
    class Meta:
        model = Job
        fields = (
            "reference",
            "direction",
            "load_type",
            "customer",
            "origin",
            "destination",
            "eta",
        )
        labels = {
            "reference": "Job reference",
            "load_type": "Load type",
            "eta": "Estimated arrival (optional)",
        }
        widgets = {"eta": forms.DateInput(attrs={"type": "date"})}

    def clean_reference(self):
        return self.cleaned_data["reference"].strip().upper()
