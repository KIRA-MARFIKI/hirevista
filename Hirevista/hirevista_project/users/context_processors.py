# users/context_processors.py
from .models import UserCVAnalysis

def history_context(request):
    """
    Menyediakan data riwayat 10 analisis terakhir untuk pengguna yang login.
    Data ini akan tersedia di semua template.
    """
    if request.user.is_authenticated:
        history_items = UserCVAnalysis.objects.filter(
            upload__user=request.user
        ).select_related(
            'upload', 
            'upload__job_requirement', 
            'upload__job_requirement__company'
        ).order_by('-analyzed_at')[:10]
        return {'user_history': history_items}
    return {}