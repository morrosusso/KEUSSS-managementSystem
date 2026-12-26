from .models import SchoolSettings


def school(request):
    try:
        s = SchoolSettings.get()
    except Exception:
        s = None
    return {"school": s}
