from django.conf import settings
from django.db import models
from django.utils import timezone

User = settings.AUTH_USER_MODEL


class ClusterReport(models.Model):
    KINDS = [("WEEKLY", "Weekly update"), ("ENROLMENT", "Enrolment statistics"), ("STAFFING", "Staffing report"),
             ("ASSESSMENT", "Assessment results"), ("ICT", "ICT infrastructure update"), ("OTHER", "Other")]
    kind = models.CharField(max_length=10, choices=KINDS, default="WEEKLY")
    title = models.CharField(max_length=200)
    week_of = models.DateField(default=timezone.localdate)
    body = models.TextField(blank=True)
    file = models.FileField(upload_to="cluster/", blank=True, null=True)
    submitted = models.BooleanField(default=False, help_text="Tick when sent to the cluster monitor")
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-week_of"]

    def __str__(self):
        return self.title


class ICTAsset(models.Model):
    item = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField(default=1)
    working = models.PositiveIntegerField(default=1)
    notes = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.item
