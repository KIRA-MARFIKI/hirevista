# admins/middleware.py
from django.shortcuts import redirect
from django.urls import reverse
from accounts.models import Role

class RoleBasedSessionMiddleware:
    """
    Middleware to prevent session mixing between admin and user roles.
    Ensures that users can only access paths appropriate to their role.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # List of admin-only paths
        admin_paths = ['/admin-panel/', '/admin-panel']
        
        # List of user-only paths  
        user_paths = ['/dashboard/', '/dashboard', '/apply/', '/apply']
        
        if request.user.is_authenticated:
            user_path = request.path
            
            # Check if user has admin role (company_admin or super_admin)
            is_admin = (hasattr(request.user, 'role') and 
                       request.user.role in [Role.COMPANY_ADMIN, Role.SUPER_ADMIN])
            
            # Check if user is trying to access admin path but is not admin
            if any(user_path.startswith(path) for path in admin_paths):
                if not is_admin:
                    # User is trying to access admin panel but is not admin
                    return redirect('users:dashboard')
            
            # Check if admin is trying to access user path
            if any(user_path.startswith(path) for path in user_paths):
                if is_admin:
                    # Admin is trying to access user dashboard
                    return redirect('admins:dashboard')
        
        response = self.get_response(request)
        return response
