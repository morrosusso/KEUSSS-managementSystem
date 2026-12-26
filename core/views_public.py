from django.http import Http404
from django.shortcuts import render
from django.views.static import serve
from django.conf import settings
from .models import SchoolSettings


def landing(request):
    return render(request, "core/landing.html")


def portal(request):
    return render(request, "core/portal.html", {"apps_open": SchoolSettings.get().applications_open})


def protected_media(request, path):
    """Branding images are public. Everything else needs a login and ownership (or staff)."""
    if path.startswith("branding/"):
        return serve(request, path, document_root=settings.MEDIA_ROOT)
    u = request.user
    if not u.is_authenticated:
        raise Http404
    if u.is_superuser or u.is_school_staff:
        return serve(request, path, document_root=settings.MEDIA_ROOT)
    from students.models import ApplicantDocument, Application
    own = (ApplicantDocument.objects.filter(file=path, application__user=u).exists()
           or Application.objects.filter(passport_photo=path, user=u).exists()
           or (u.photo and u.photo.name == path))
    if not own:
        raise Http404
    return serve(request, path, document_root=settings.MEDIA_ROOT)
