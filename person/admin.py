from django.contrib import admin

from .models import Person

# Register your models here.
@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("pk", "full_name", "slug", "details_fetched", "created_at", "updated_at")
    prepopulated_fields = {"slug": ("full_name",)}
    search_fields = ("pk", "full_name")
    list_filter = ("created_at", "updated_at")