from django.contrib import admin
from .models import Client, Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ("email", "phone", "status", "created_at")
    list_filter = ("status", "client")
    search_fields = ("email", "phone", "message")


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name", "business_description")
