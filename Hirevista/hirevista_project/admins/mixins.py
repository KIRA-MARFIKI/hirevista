# admins/mixins.py
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy

class AdminRequiredMixin:
    """
    Mixin to ensure user is logged in and is a super admin.
    """
    login_url = reverse_lazy('accounts:login')
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Silakan login terlebih dahulu.')
            return redirect(self.login_url)
            
        if not hasattr(request.user, 'roles') or request.user.roles != 'SUPER_ADMIN':
            messages.error(request, 'Anda tidak memiliki izin untuk mengakses halaman ini.')
            return redirect('home')
            
        return super().dispatch(request, *args, **kwargs)
