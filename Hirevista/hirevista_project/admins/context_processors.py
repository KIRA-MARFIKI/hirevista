# admins/context_processors.py
from .models import Notification
from django.utils import timezone

def notifications(request):
    """
    Context processor to add notification data to all templates.
    Provides:
    - unread_notifications: List of unread notifications (max 5) - for existing functionality
    - has_unread: Boolean indicating if there are any unread notifications - for existing functionality
    - user_notifications: All user notifications (for modal) - NEW
    - unread_notifications_count: Count of unread notifications - NEW
    """
    if not request.user.is_authenticated:
        return {
            'unread_notifications': [],
            'has_unread': False,
            'user_notifications': [],
            'unread_notifications_count': 0,
        }
    
    # Get all user notifications
    user_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    
    # Get unread notifications count
    unread_count = user_notifications.filter(is_read=False).count()
    
    return {
        # Existing variables (for backward compatibility)
        'unread_notifications': user_notifications.filter(
            is_read=False,
            created_at__gte=timezone.now() - timezone.timedelta(days=30)
        )[:5],
        'has_unread': unread_count > 0,
        
        # New variables for notification modal
        'user_notifications': user_notifications,
        'unread_notifications_count': unread_count,
    }