# hirevista_project/urls.py
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from accounts.views import login_view, logout_view 
from django.contrib.auth import logout as auth_logout 
from admins.custom_admin import admin_site as custom_admin_site
from users.views import dashboard

def root_view(request):
    """
    Fungsi untuk memastikan logout saat pertama kali mengakses aplikasi.
    Ini memastikan tidak ada session yang tersisa dari admin atau user sebelumnya.
    """
    # Jika user sudah login (baik admin atau user biasa), logout terlebih dahulu
    if request.user.is_authenticated:
        auth_logout(request)
        # Redirect ke dashboard setelah logout untuk memastikan session bersih
        return redirect('root-dashboard')
    
    # Jika belum login, langsung ke dashboard
    return redirect('root-dashboard')

urlpatterns = [
    # 1) Root ("/") -> logout otomatis kemudian ke dashboard
    path('', root_view, name='root'),
    # Dashboard users (setelah logout otomatis)
    path('dashboard/', dashboard, name='root-dashboard'),
    # 2) Admin site - Using our custom admin 
    path('admin/', custom_admin_site.urls),  # Django admin interface 
    # Admin panel login/logout (using our custom views) 
    path('admin-panel/login/', login_view, name='admin_login'), 
    path('admin-panel/logout/', logout_view, name='admin_logout'), 
    # 3) Login & signup 
    path('accounts/', include('accounts.urls')),
    # 4) Dashboard user 
    path('users/', include('users.urls')),
    # 5) Dashboard admin - Protected admin panel 
    path('admin-panel/', include('admins.urls', namespace='admins')),
    # 6) Live-reload (dev) 
    path('__reload__/', include('django_browser_reload.urls')), 
]

# Serve media files in development
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Serve static files in development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)