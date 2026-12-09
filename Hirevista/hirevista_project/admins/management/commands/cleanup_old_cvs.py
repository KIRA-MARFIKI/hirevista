from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from users.models import users_UploadedCV
from django.db.models import F

class Command(BaseCommand):
    help = 'Cleans up old, lower-scoring duplicate CVs for the same user and job position.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting CV cleanup process...'))

        # Get all CVs that have an associated analysis and job requirement
        cvs_to_check = users_UploadedCV.objects.exclude(analysis__isnull=True).exclude(job_requirement__isnull=True).order_by(
            'user_id', 'job_requirement_id', '-analysis__top1_percentage', '-uploaded_at'
        )

        # Use a set to track the CVs we want to keep (the best one for each user/job combo)
        kept_cvs_ids = set()
        processed_user_job_pairs = set()

        for cv in cvs_to_check:
            user_job_pair = (cv.user_id, cv.job_requirement_id)
            if user_job_pair not in processed_user_job_pairs:
                # This is the first time we see this combination, so it's the best one.
                # Keep it.
                kept_cvs_ids.add(cv.id)
                processed_user_job_pairs.add(user_job_pair)

        # Now, find all CVs that are NOT in our 'kept' list and are older than 24 hours
        twenty_four_hours_ago = timezone.now() - timedelta(hours=24)

        cvs_to_delete = users_UploadedCV.objects.exclude(id__in=kept_cvs_ids).filter(
            uploaded_at__lt=twenty_four_hours_ago
        )

        # Get the count before deleting
        delete_count = cvs_to_delete.count()

        if delete_count > 0:
            for cv in cvs_to_delete:
                if cv.cv_file:
                    try:
                        cv.cv_file.delete(save=False)
                    except Exception:
                        pass
            cvs_to_delete.delete()
            self.stdout.write(self.style.SUCCESS(f'Successfully deleted {delete_count} old duplicate CV(s).'))
        else:
            self.stdout.write(self.style.WARNING('No old duplicate CVs found to delete.'))

        self.stdout.write(self.style.SUCCESS('CV cleanup process finished.'))
