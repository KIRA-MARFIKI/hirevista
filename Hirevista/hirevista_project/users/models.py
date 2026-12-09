# users/models.py
from django.db import models
from django.conf import settings
from admins.models import JobPosting
from django.core.validators import MinValueValidator, MaxValueValidator

def user_cv_upload_path(instance, filename):
    return f'cvs/{filename}'

class users_UploadedCV(models.Model):
    STATUS_CHOICES = (
        ('menunggu', 'Menunggu Persetujuan'),
        ('diterima', 'Diterima'),
        ('ditolak', 'Ditolak'),
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='users_uploaded_cvs'
    )
    job_requirement = models.ForeignKey(
        JobPosting,
        on_delete=models.CASCADE,
        null=True,
        verbose_name='Posisi/Kriteria'
    )
    cv_file = models.FileField(
        upload_to=user_cv_upload_path,
        verbose_name='File CV'
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    raw_text = models.TextField(
        blank=True,
        help_text='Teks hasil OCR dari CV'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='menunggu',
        verbose_name='Status Lamaran'
    )
    def __str__(self):
        user_label = self.user.email if self.user else 'Anon'
        job_label = self.job_requirement.title if self.job_requirement else 'Tanpa Posisi'
        return f"CV {user_label} untuk {job_label}"
    class Meta:
        verbose_name = 'Uploaded CV'
        verbose_name_plural = 'Uploaded CVs'
        ordering = ['-uploaded_at']

class UserCVAnalysis(models.Model):
    upload = models.OneToOneField(
        'users_UploadedCV', 
        on_delete=models.CASCADE,
        related_name='analysis',
        verbose_name='CV Pengguna yang Dianalisis'
    )
    top1_position = models.CharField(max_length=255, verbose_name="Posisi Peringkat #1", help_text="Nama posisi peringkat #1.", null=True, blank=True)
    top1_percentage = models.FloatField(verbose_name="Persentase #1", help_text="Skor kecocokan untuk posisi #1.", null=True, blank=True)
    top2_position = models.CharField(max_length=255, verbose_name="Posisi Peringkat #2", help_text="Nama posisi peringkat #2.", null=True, blank=True)
    top2_percentage = models.FloatField(verbose_name="Persentase #2", help_text="Skor kecocokan untuk posisi #2.", null=True, blank=True)
    top3_position = models.CharField(max_length=255, verbose_name="Posisi Peringkat #3", help_text="Nama posisi peringkat #3.", null=True, blank=True)
    top3_percentage = models.FloatField(verbose_name="Persentase #3", help_text="Skor kecocokan untuk posisi #3.", null=True, blank=True)
    top4_position = models.CharField(max_length=255, verbose_name="Posisi Peringkat #4", help_text="Nama posisi peringkat #4.", null=True, blank=True)
    top4_percentage = models.FloatField(verbose_name="Persentase #4", help_text="Skor kecocokan untuk posisi #4.", null=True, blank=True)
    top5_position = models.CharField(max_length=255, verbose_name="Posisi Peringkat #5", help_text="Nama posisi peringkat #5.", null=True, blank=True)
    top5_percentage = models.FloatField(verbose_name="Persentase #5", help_text="Skor kecocokan untuk posisi #5.", null=True, blank=True)
    top_kemungkinan_position = models.CharField(max_length=255, verbose_name="Posisi Peringkat #6", help_text="Nama posisi peringkat #6.", null=True, blank=True)
    top_kemungkinan_percentage = models.FloatField(verbose_name="Persentase #6", help_text="Skor kecocokan untuk posisi #6.", null=True, blank=True)
    comments = models.TextField(blank=True, help_text="Komentar kekuatan utama dari AI")
    suggestions = models.TextField(blank=True, help_text="Saran perbaikan dari AI")
    analyzed_at = models.DateTimeField(auto_now_add=True, verbose_name="Waktu Analisis")

    def __str__(self):
        try:
            return f"Analisis untuk '{self.upload.cv_file.name}' - Top: {self.top1_position}"
        except:
            return f"Analisis CV (ID: {self.pk})"
    class Meta:
        verbose_name = 'Analisis CV Pengguna'
        verbose_name_plural = 'Analisis CV Pengguna'
        ordering = ['-analyzed_at']

class UserFeedback(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='feedbacks',
        verbose_name='Pengirim Umpan Balik'
    )
    rating = models.IntegerField(
        verbose_name='Rating Bintang',
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text='Rating dari 1 (terendah) sampai 5 (tertinggi)'
    )
    feedback_text = models.TextField(
        verbose_name='Teks Umpan Balik',
        blank=True,
        help_text='Komentar atau saran dari pengguna'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        user_info = self.user.email if self.user else 'Anonim'
        return f"Feedback dari {user_info} - Rating: {self.rating} ({self.created_at.strftime('%Y-%m-%d')})"

    class Meta:
        verbose_name = 'Umpan Balik Pengguna'
        verbose_name_plural = 'Umpan Balik Pengguna'
        ordering = ['-created_at']
