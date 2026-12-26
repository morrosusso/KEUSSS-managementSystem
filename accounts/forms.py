from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm


class PortalLoginForm(AuthenticationForm):
    username = forms.CharField(label="Student ID / Username / Email", widget=forms.TextInput(
        attrs={"class": "form-control", "autofocus": True}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control"}))


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-control"
