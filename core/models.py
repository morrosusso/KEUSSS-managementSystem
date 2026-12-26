from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


class SchoolSettings(models.Model):
    """Single row. Edit it in /admin/ > School settings."""
    school_name = models.CharField(max_length=200, default="Kanifing East Senior Secondary School")
    motto = models.CharField(max_length=200, blank=True)
    address = models.CharField(max_length=255, blank=True, default="Kanifing East, The Gambia")
    phone = models.CharField(max_length=60, blank=True)
    email = models.EmailField(blank=True)
    logo = models.ImageField(upload_to="branding/", blank=True, null=True)
    hero_image = models.ImageField(upload_to="branding/", blank=True, null=True,
                                   help_text="Background photo for the public landing page")
    about = models.TextField(blank=True, help_text="Short welcome text shown on the landing page")
    theme_color = models.CharField(max_length=7, default="#0b5d3b", help_text="Hex colour, e.g. #0b5d3b")
    system_version = models.CharField(max_length=20, default="0.0.1")
    # Admissions
    admissions_open = models.BooleanField("Admissions open", default=False,
                                          help_text="Switch OFF to close applications immediately.")
    admissions_opens_on = models.DateField(null=True, blank=True, help_text="Optional. Leave empty for no start date.")
    admissions_closes_on = models.DateField(null=True, blank=True, help_text="Optional. Leave empty for no end date.")
    admissions_message = models.CharField(max_length=255, blank=True,
                                          default="Applications are currently closed. Please check back later.")
    # Library
    library_fine_per_day = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("5.00"))
    library_loan_days = models.PositiveIntegerField(default=14)
    # Assessment
    pass_mark = models.PositiveIntegerField(default=50)

    class Meta:
        verbose_name = "School settings"
        verbose_name_plural = "School settings"

    def __str__(self):
        return "School settings"

    @classmethod
    def get(cls):
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create(school_name=getattr(settings, "SCHOOL_NAME", "School"))
        return obj

    @property
    def applications_open(self):
        if not self.admissions_open:
            return False
        today = timezone.localdate()
        if self.admissions_opens_on and today < self.admissions_opens_on:
            return False
        if self.admissions_closes_on and today > self.admissions_closes_on:
            return False
        return True
