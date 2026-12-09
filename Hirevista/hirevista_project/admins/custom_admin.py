# admins/custom_admin.py
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.utils.translation import gettext_lazy as _
from accounts.models import Company, Role
from admins.models import JobPosting, CVUpload, ParsedResume, Notification, CompanyContactInfo
from users.models import users_UploadedCV, UserCVAnalysis

User = get_user_model()
class CustomUserAdmin(UserAdmin):
    """Custom admin for the custom user model"""
    model = User
    list_display = ('email', 'full_name', 'company', 'is_staff', 'is_active', 'role')
    list_filter = ('is_staff', 'is_active', 'role')
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        (_('Personal info'), {'fields': ('full_name', 'company')}),
        (_('Permissions'), {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions', 'role'),
        }),
        (_('Important dates'), {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2', 'is_staff', 'is_active', 'role'),
        }),
    )
    search_fields = ('email', 'full_name', 'company__company_name')
    ordering = ('email',)

class HireVistaAdminSite(admin.AdminSite):
    site_header = 'HireVista Administration'
    site_title = 'HireVista Admin'
    index_title = 'Welcome to HireVista Admin'
    
    login_template = 'admin/login.html'
    index_template = 'admin/index.html'
    app_index_template = 'admin/app_index.html'
    enable_nav_sidebar = True
    
    def each_context(self, request):
        context = super().each_context(request)
        context['site_header'] = self.site_header
        context['site_title'] = self.site_title
        context['site_url'] = '/'
        return context
    
    def has_permission(self, request):
        """
        Override to check if the user is a super admin
        """
        return (
            request.user.is_active and
            request.user.is_authenticated and
            (request.user.is_superuser or request.user.role == Role.SUPER_ADMIN)
        )
    def has_module_permission(self, request):
        """
        Only superadmins can see the admin module.
        """
        return self.has_permission(request)
        
admin_site = HireVistaAdminSite(name='admin')
admin_site.register(User, CustomUserAdmin)
for _model in (
    Company,
    JobPosting,
    CVUpload,
    ParsedResume,
    Notification,
    CompanyContactInfo,
    users_UploadedCV,
    UserCVAnalysis,
):
    if not admin_site.is_registered(_model):
        admin_site.register(_model)
