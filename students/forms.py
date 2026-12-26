from django import forms
from django.contrib.auth import get_user_model
from .models import Application, ApplicantDocument

User = get_user_model()


class ApplicantSignupForm(forms.Form):
    full_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    gender = forms.ChoiceField(choices=[("M", "Male"), ("F", "Female")])
    password = forms.CharField(widget=forms.PasswordInput, min_length=6)
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    def clean_email(self):
        e = self.cleaned_data["email"].lower()
        if User.objects.filter(username__iexact=e).exists() or User.objects.filter(email__iexact=e).exists():
            raise forms.ValidationError("An account with this email already exists. Please log in.")
        return e

    def clean(self):
        d = super().clean()
        if d.get("password") and d.get("password") != d.get("confirm_password"):
            self.add_error("confirm_password", "Passwords do not match.")
        return d


ALLOWED_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".doc", ".docx"}
MAX_MB = 10


def check_upload(f):
    import os
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise forms.ValidationError("Allowed files: PDF, PNG, JPG, JPEG, WEBP, DOC, DOCX.")
    if f.size > MAX_MB * 1024 * 1024:
        raise forms.ValidationError(f"File too large (max {MAX_MB} MB).")
    return f


class ApplicationForm(forms.ModelForm):
    results_file = forms.FileField(required=False, label="Exam results (WASSCE / WAEC / school report) – PDF, PNG or JPG")
    birth_certificate = forms.FileField(required=False, label="Birth certificate – PDF, PNG or JPG")
    other_file = forms.FileField(required=False, label="Any other supporting document")

    class Meta:
        model = Application
        fields = ["kind", "applying_for_grade", "applying_for_track", "date_of_birth", "place_of_birth", "nationality",
                  "religion", "home_address", "phone", "previous_school", "previous_grade", "aggregate", "special_needs",
                  "guardian_name", "guardian_relationship", "guardian_phone", "guardian_email", "guardian_address",
                  "guardian_occupation", "passport_photo"]
        widgets = {"date_of_birth": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def clean_results_file(self):
        f = self.cleaned_data.get("results_file")
        return check_upload(f) if f else f

    def clean_birth_certificate(self):
        f = self.cleaned_data.get("birth_certificate")
        return check_upload(f) if f else f

    def clean_other_file(self):
        f = self.cleaned_data.get("other_file")
        return check_upload(f) if f else f

    def clean(self):
        d = super().clean()
        g, t = d.get("applying_for_grade"), d.get("applying_for_track")
        if g and g >= 10 and t == "NONE":
            self.add_error("applying_for_track", "Choose Arts, Science or Commerce for grades 10-12.")
        if g and g <= 9:
            d["applying_for_track"] = "NONE"
        return d


class DocumentForm(forms.ModelForm):
    class Meta:
        model = ApplicantDocument
        fields = ["label", "file"]

    def clean_file(self):
        return check_upload(self.cleaned_data["file"])
