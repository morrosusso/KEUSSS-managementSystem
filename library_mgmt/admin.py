from django.contrib import admin
from django.utils import timezone
from .models import Book, BorrowRecord


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "category", "copies", "available")
    search_fields = ("title", "author", "isbn")


@admin.register(BorrowRecord)
class BorrowAdmin(admin.ModelAdmin):
    list_display = ("book", "borrower", "borrowed_on", "due_on", "returned_on", "is_overdue", "fine")
    list_filter = ("returned_on", "borrowed_on")
    autocomplete_fields = ("borrower",)
    actions = ["mark_returned"]

    @admin.action(description="Mark as returned today")
    def mark_returned(self, request, qs):
        qs.filter(returned_on__isnull=True).update(returned_on=timezone.localdate())
