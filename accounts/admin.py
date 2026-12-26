import secrets
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import PermissionDenied
from .models import User, Role


def last_superuser(obj):
    return obj.is_superuser and obj.is_active and not User.objects.filter(
        is_superuser=True, is_active=True).exclude(pk=obj.pk).exists()


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "get_full_name", "role", "phone", "is_active", "is_staff", "is_superuser")
    list_filter = ("role", "is_active", "is_staff", "is_superuser", "groups")
    search_fields = ("username", "first_name", "last_name", "email", "phone")
    fieldsets = UserAdmin.fieldsets + (("School", {"fields": ("role", "phone", "gender", "photo")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("School", {"fields": ("first_name", "last_name", "email", "role", "phone", "gender")}),)
    actions = ["reset_random_password", "deactivate", "activate"]

    def has_delete_permission(self, request, obj=None):
        if obj is not None and last_superuser(obj):
            return False
        return super().has_delete_permission(request, obj)

    def delete_queryset(self, request, queryset):
        keep = [u.pk for u in queryset if last_superuser(u)]
        if keep:
            messages.error(request, "The last super admin cannot be deleted.")
            queryset = queryset.exclude(pk__in=keep)
        queryset.delete()

    def _guard_admin_changes(self, request, obj):
        """Only super admins may create or remove admins."""
        if request.user.is_superuser:
            return
        if obj.pk:
            old = User.objects.get(pk=obj.pk)
            if (old.is_superuser != obj.is_superuser) or (old.is_staff != obj.is_staff and obj.role not in {Role.TEACHER}):
                raise PermissionDenied("Only a super admin can change admin rights.")
        elif obj.is_superuser:
            raise PermissionDenied("Only a super admin can create a super admin.")

    def save_model(self, request, obj, form, change):
        self._guard_admin_changes(request, obj)
        if obj.pk and last_superuser(User.objects.get(pk=obj.pk)) and (not obj.is_superuser or not obj.is_active) and obj.role != Role.PRINCIPAL:
            messages.error(request, "The last super admin cannot be demoted or deactivated.")
            obj.is_superuser, obj.is_active = True, True
        super().save_model(request, obj, form, change)

    @admin.action(description="Reset to a new random 6-digit password (shown once)")
    def reset_random_password(self, request, queryset):
        out = []
        for u in queryset:
            pw = "".join(secrets.choice("0123456789") for _ in range(6))
            u.set_password(pw)
            u.save()
            if hasattr(u, "student_profile"):
                u.student_profile.initial_password = pw
                u.student_profile.save(update_fields=["initial_password"])
            out.append(f"{u.username}: {pw}")
        messages.success(request, "New passwords – " + " | ".join(out))

    @admin.action(description="Deactivate selected accounts")
    def deactivate(self, request, queryset):
        queryset = queryset.exclude(pk__in=[u.pk for u in queryset if last_superuser(u)])
        queryset.update(is_active=False)

    @admin.action(description="Activate selected accounts")
    def activate(self, request, queryset):
        queryset.update(is_active=True)
