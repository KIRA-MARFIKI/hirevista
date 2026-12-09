# admins/mixins.py
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy

class AdminRequiredMixin:
    """
    Mixin to ensure user is logged in and has an admin role (super_admin or company_admin).
    """
    login_url = reverse_lazy('accounts:login')
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Silakan login terlebih dahulu.')
            return redirect(self.login_url)
            
        is_admin = (
            getattr(request.user, 'is_super_admin', False)
            or getattr(request.user, 'is_company_admin', False)
            or getattr(request.user, 'is_superuser', False)
        )
        if not is_admin:
            messages.error(request, 'Anda tidak memiliki izin untuk mengakses halaman ini.')
            return redirect('users:dashboard')
            
        return super().dispatch(request, *args, **kwargs)
