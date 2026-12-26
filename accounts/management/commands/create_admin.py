import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model


class Command(BaseCommand):
    help = "Create the first super admin from DJANGO_SUPERUSER_* environment variables (idempotent)."

    def handle(self, *args, **opts):
        User = get_user_model()
        u = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        p = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        e = os.environ.get("DJANGO_SUPERUSER_EMAIL", "")
        if not u or not p:
            self.stdout.write("DJANGO_SUPERUSER_* not set; skipping.")
            return
        if User.objects.filter(username=u).exists():
            self.stdout.write(f"Super admin '{u}' already exists.")
            return
        User.objects.create_superuser(username=u, email=e, password=p, role="PRINCIPAL")
        self.stdout.write(self.style.SUCCESS(f"Super admin '{u}' created."))
