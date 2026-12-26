from django.contrib.auth.views import LoginView, PasswordChangeView
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse_lazy
from .forms import PortalLoginForm, StyledPasswordChangeForm


class PortalLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = PortalLoginForm
    redirect_authenticated_user = True


class PortalPasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        resp = super().form_valid(form)
        s = getattr(self.request.user, "student_profile", None)
        if s and s.initial_password:
            s.initial_password = ""
            s.save(update_fields=["initial_password"])
        return resp


@login_required
def profile(request):
    return render(request, "accounts/profile.html")
