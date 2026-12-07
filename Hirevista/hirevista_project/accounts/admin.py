# accounts/admin.py

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, Company

@admin.register(Company)
class Company_Admins(admin.ModelAdmin):
    list_display = ('company_name', 'description', 'created_at')
    search_fields = ('company_name',)
    ordering = ('company_name',)

@admin.register(CustomUser)
class Admins(UserAdmin):
    list_display = ('full_name', 'email', 'role', 'company', 'is_active')
    list_filter = ('role', 'company', 'is_active')
    search_fields = ('full_name', 'email')
    ordering = ('email',)
    
    fieldsets = (
        (None, {'fields': ('email', 'full_name', 'password')}),
        ('Peran & Perusahaan', {'fields': ('role', 'company')}),
        ('Status', {'fields': ('is_active', 'is_staff', 'is_superuser')}),
        ('Tanggal', {'fields': ('last_login', 'date_joined')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'full_name', 'password1', 'password2', 'role', 'company'),
        }),
    )
