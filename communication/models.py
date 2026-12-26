from django.conf import settings
from django.db import models
from django.utils import timezone
from academics.models import Department

User = settings.AUTH_USER_MODEL


class Notice(models.Model):
    AUDIENCE = [("ALL", "Everyone"), ("STAFF", "All staff"), ("TEACHERS", "Teachers"), ("NONTEACHING", "Non-teaching staff"),
                ("PARENTS", "Parents / PTA"), ("STUDENTS", "Students")]
    title = models.CharField(max_length=200)
    body = models.TextField()
    audience = models.CharField(max_length=12, choices=AUDIENCE, default="ALL")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL,
                                   help_text="Fill in to make this a department channel post")
    is_active = models.BooleanField(default=True)
    is_event = models.BooleanField(default=False, help_text="Show under Events & schedules")
    event_date = models.DateField(null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class DirectMessage(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_messages")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_messages")
    subject = models.CharField(max_length=200)
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self):
        return self.subject


class SMSLog(models.Model):
    """Record of parent SMS alerts. (Real sending through a gateway is a later phase.)"""
    recipient_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30)
    message = models.CharField(max_length=480)
    status = models.CharField(max_length=10, choices=[("QUEUED", "Queued"), ("SENT", "Sent"), ("FAILED", "Failed")], default="QUEUED")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.phone}: {self.message[:30]}"
