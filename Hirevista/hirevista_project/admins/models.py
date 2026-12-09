# admins/models.py
from django.db import models
from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.utils.translation import gettext_lazy as _
import os
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from datetime import timedelta

# Fungsi untuk path upload file
def user_cv_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    new_filename = f"cv_{instance.user.id if instance.user else 0}_{os.urandom(8).hex()}.{ext}"
    return os.path.join('resumes', new_filename)

# Model Lowongan Pekerjaan
class JobPosting(models.Model):
    class ExperienceLevel(models.TextChoices):
        NO_EXPERIENCE = "Tanpa Pengalaman", _("Tanpa Pengalaman")
        LESS_THAN_A_YEAR = "Kurang 1 Tahun", _("Kurang dari 1 Tahun")
        ONE_YEAR = "1 Tahun", _("1 Tahun")
        TWO_YEARS = "2 Tahun", _("2 Tahun")
        THREE_YEARS = "3 Tahun", _("3 Tahun")

    class Gender(models.TextChoices):
        FEMALE = "Perempuan", _("Perempuan")
        MALE = "Laki-laki", _("Laki-laki")
        ANY = "Laki-laki & Perempuan", _("Laki-laki & Perempuan")

    class JobType(models.TextChoices):
        FULL_TIME = "fulltime", _("Full Time")
        FREELANCE = "remote", _("Freelance/Remote")

    class SalaryType(models.TextChoices):
        DAILY = "hari", _("Harian")
        WEEKLY = "minggu", _("Mingguan")
        MONTHLY = "bulan", _("Bulanan")

    company = models.ForeignKey(
        'accounts.Company',
        on_delete=models.CASCADE,
        related_name='job_postings',
        verbose_name=_('Perusahaan')
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_job_postings',
        verbose_name=_('Dibuat oleh')
    )
    title = models.CharField(_('Judul Posisi'), max_length=100)
    department = models.CharField(_('Divisi'), max_length=100, blank=True)
    salary = models.PositiveIntegerField(_('Nominal Gaji'), null=True, blank=True)
    salary_type = models.CharField(
        _('Jenis Gaji'), max_length=10, choices=SalaryType.choices, default=SalaryType.MONTHLY
    )
    job_type = models.CharField(
        _('Tipe Pekerjaan'), max_length=10, choices=JobType.choices, default=JobType.FULL_TIME
    )
    experience_level = models.CharField(
        _('Tingkat Pengalaman'), max_length=20, choices=ExperienceLevel.choices, default=ExperienceLevel.NO_EXPERIENCE
    )
    gender = models.CharField(
        _('Gender'), max_length=50, choices=Gender.choices, default=Gender.ANY
    )
    education_level = models.CharField(_('Tingkat Pendidikan'), max_length=100, blank=True)
    age_requirement = models.CharField(_('Syarat Umur'), max_length=50, blank=True)
    location = models.TextField(_('Lokasi'))
    requirements = models.TextField(_('Syarat & Kualifikasi'))
    description = models.TextField(_('Deskripsi Pekerjaan'))
    
    # New fields for job duration and matching
    active_duration = models.PositiveIntegerField(
        _('Durasi Aktif (hari)'), 
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
        help_text=_('Durasi lowongan aktif dalam hari (1-365 hari)')
    )
    expires_at = models.DateTimeField(
        _('Berakhir pada'), 
        null=True, 
        blank=True,
        help_text=_('Waktu berakhirnya lowongan (otomatis dihitung)')
    )
    match_threshold = models.PositiveIntegerField(
        _('Batas Kecocokan (%)'),
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text=_('Persentase minimal kecocokan CV dengan lowongan (0-100%)')
    )
    
    is_active = models.BooleanField(_('Aktif'), default=True, db_index=True)
    created_at = models.DateTimeField(_('Dibuat pada'), auto_now_add=True)
    updated_at = models.DateTimeField(_('Diperbarui pada'), auto_now=True)

    class Meta:
        verbose_name = _('Lowongan Pekerjaan')
        verbose_name_plural = _('Lowongan Pekerjaan')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.company.company_name}"
    
    def save(self, *args, **kwargs):
        # Auto-calculate expires_at based on active_duration
        if not self.expires_at and self.active_duration:
            self.expires_at = timezone.now() + timedelta(days=self.active_duration)
        super().save(*args, **kwargs)
    
    @property
    def is_expired(self):
        """Check if job posting has expired"""
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False
    
    @property
    def days_remaining(self):
        """Get remaining days until expiration"""
        if self.expires_at:
            remaining = self.expires_at - timezone.now()
            return max(0, remaining.days)
        return 0
    
    @property
    def status_display(self):
        """Get human-readable status"""
        if not self.is_active:
            return "Nonaktif"
        elif self.is_expired:
            return "Berakhir"
        else:
            return "Aktif"

# =========admins/models.py BAGIAN CV =========
# Model Unggahan CV
class CVUpload(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', _('Menunggu')
        PROCESSING = 'processing', _('Sedang Diproses')
        COMPLETED = 'completed', _('Selesai')
        FAILED = 'failed', _('Gagal')
        REJECTED = 'rejected', _('Ditolak')
        ACCEPTED = 'accepted', _('Diterima')
    
    class ProcessingRole(models.TextChoices):
        ADMIN = 'admin', _('Admin')
        USER = 'user', _('User')
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cv_uploads',
        verbose_name=_('Pengunggah')
    )
    file = models.FileField(
        upload_to=user_cv_upload_path,
        verbose_name=_('File CV'),
        validators=[FileExtensionValidator(['pdf', 'docx', 'doc'])]
    )
    status = models.CharField(
        _('Status Pemrosesan'), max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    role = models.CharField(
        _('Role Pengunggah'), 
        max_length=10, 
        choices=ProcessingRole.choices, 
        default=ProcessingRole.USER,
        db_index=True,
        help_text=_('Role yang mengunggah CV ini (admin atau user)')
    )
    uploaded_at = models.DateTimeField(_('Waktu Unggah'), auto_now_add=True)

    def __str__(self):
        user_info = (self.user.full_name or self.user.email) if self.user else 'Anonim'
        return f"CV #{self.id or 'baru'} oleh {user_info}"

# Model Hasil Parsing CV
class ParsedResume(models.Model):
    class ProcessingRole(models.TextChoices):
        ADMIN = 'admin', _('Admin')
        USER = 'user', _('User')
    
    upload = models.OneToOneField(
        CVUpload,
        on_delete=models.CASCADE,
        related_name='parsed_resume',
        verbose_name=_('Unggahan CV Asli')
    )
    role = models.CharField(
        _('Role Pemroses'), 
        max_length=10, 
        choices=ProcessingRole.choices, 
        default=ProcessingRole.ADMIN,
        db_index=True,
        help_text=_('Role yang memproses CV ini (admin atau user)')
    )
    full_name = models.CharField(_('Nama Lengkap'), max_length=255, db_index=True, blank=True)
    address = models.TextField(_('Alamat'), blank=True)
    linkedin = models.URLField(_('URL LinkedIn'), null=True, blank=True)
    emails = models.JSONField(_('Daftar Email'), default=list, blank=True)
    phones = models.JSONField(_('Daftar Nomor Telepon'), default=list, blank=True)
    extracted_text = models.TextField(_('Teks Lengkap Hasil OCR'), blank=True)
    raw_parsed_data = models.JSONField(_('Data Mentah Hasil Parsing'), default=dict, blank=True)
    created_at = models.DateTimeField(_('Waktu Dibuat'), auto_now_add=True)
    updated_at = models.DateTimeField(_('Waktu Diperbarui'), auto_now=True)
    is_enhanced = models.BooleanField(_('Telah Disempurnakan'), default=False,
                                    help_text=_('Menandai apakah data sudah disempurnakan oleh AI'))

    class Meta:
        verbose_name = _('CV Terparsing')
        verbose_name_plural = _('CV Terparsing')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['role', 'created_at']),
            models.Index(fields=['is_enhanced']),
        ]

    def __str__(self):
        role_display = self.get_role_display()
        return f"{self.full_name or f'CV Parsed ID: {self.id}'} ({role_display})"
    
    @classmethod
    def create_from_parsed_data(cls, cv_upload, parsed_data, role=ProcessingRole.ADMIN):
        """
        Create or update a ParsedResume instance from parsed data.
        Supports both English keys from parse_resume() and legacy Indonesian keys.
        """
        data = parsed_data or {}
        full_name = data.get('full_name') or data.get('nama_lengkap') or ''
        address = data.get('address') or data.get('alamat') or ''
        linkedin = data.get('linkedin') or None
        emails = data.get('emails') if data.get('emails') is not None else data.get('email', [])
        phones = data.get('phones') if data.get('phones') is not None else data.get('phone', [])
        if isinstance(emails, str):
            emails = [emails] if emails else []
        if isinstance(phones, str):
            phones = [phones] if phones else []

        parsed_resume, created = cls.objects.update_or_create(
            upload=cv_upload,
            defaults={
                'role': role,
                'full_name': full_name,
                'address': address,
                'linkedin': linkedin,
                'emails': emails,
                'phones': phones,
                'extracted_text': data.get('extracted_text', ''),
                'raw_parsed_data': data,
                'is_enhanced': False  # Will be set to True after AI enhancement
            }
        )
        return parsed_resume
    
    def enhance_with_ai(self, ai_enhanced_data):
        """
        Update the parsed resume with AI-enhanced data.
        Supports both English and Indonesian keys.
        """
        data = ai_enhanced_data or {}
        self.full_name = data.get('full_name') or data.get('nama_lengkap') or self.full_name
        self.address = data.get('address') or data.get('alamat') or self.address
        self.linkedin = data.get('linkedin') or self.linkedin
        emails = data.get('emails') if data.get('emails') is not None else data.get('email')
        phones = data.get('phones') if data.get('phones') is not None else data.get('phone')
        if emails is not None:
            self.emails = emails
        if phones is not None:
            self.phones = phones
        self.raw_parsed_data = data
        self.is_enhanced = True
        self.save(update_fields=[
            'full_name', 'address', 'linkedin', 'emails', 
            'phones', 'raw_parsed_data', 'is_enhanced', 'updated_at'
        ])

# Model Entri Spesifik dari CV
class ResumeEntry(models.Model):
    class Category(models.TextChoices):
        EDUCATION = 'education', _('Pendidikan')
        EXPERIENCE = 'experience', _('Pengalaman')
        CERTIFICATE = 'certificate', _('Sertifikat')
        ORGANIZATION = 'organization', _('Organisasi')
        SKILL = 'skill', _('Keahlian')
        OTHER_INFO = 'other_information', _('Informasi Lain')

    resume = models.ForeignKey(
        ParsedResume, 
        on_delete=models.CASCADE, 
        related_name='entries',
        verbose_name=_('CV Terparsing')
    )
    category = models.CharField(
        _('Kategori'), max_length=20, choices=Category.choices, db_index=True
    )
    content = models.TextField(_('Isi Konten'))

    class Meta:
        verbose_name = _('Entri CV')
        verbose_name_plural = _('Entri CV')
        ordering = ['resume', 'category']
        indexes = [
            models.Index(fields=['resume', 'category']),
        ]
    def __str__(self):
        return f"{self.get_category_display()}: {self.content[:50]}..."

# Model Notifikasi
class Notification(models.Model):
    class NotificationType(models.TextChoices):
        SYSTEM = 'system', _('Sistem')
        CV_UPLOAD = 'cv_upload', _('Unggahan CV')
        JOB_MATCH = 'job_match', _('Kecocokan Pekerjaan')
        APPROVAL = 'approval', _('Persetujuan')
        REJECTION = 'rejection', _('Penolakan')
        CV_UPLOADED = 'cv_uploaded', _('CV Baru Diunggah')
        CV_PROCESSED = 'cv_processed', _('CV Selesai Diproses')
        APPLICATION = 'application', _('Lamaran Baru')

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name=_('Pengguna')
    )
    title = models.CharField(_('Judul'), max_length=100)
    message = models.TextField(_('Pesan'))
    notification_type = models.CharField(
        _('Tipe Notifikasi'), max_length=20, choices=NotificationType.choices, default=NotificationType.SYSTEM
    )
    is_read = models.BooleanField(_('Telah Dibaca'), default=False, db_index=True)
    created_at = models.DateTimeField(_('Waktu Dibuat'), auto_now_add=True)

    class Meta:
        verbose_name = _('Notifikasi')
        verbose_name_plural = _('Notifikasi')
        ordering = ['-created_at']

    def __str__(self):
        user_info = (self.user.full_name or self.user.email) if self.user else 'Anonim'
        return f"Notifikasi untuk {user_info}: {self.title}"

# === admins/models.py BAGIAN CONTACT INFO ===
class CompanyContactInfo(models.Model):
    company = models.OneToOneField(
        'accounts.Company',
        on_delete=models.CASCADE,
        related_name='contact_info',
        verbose_name='Perusahaan'
    )
    website_url = models.URLField(
        verbose_name='Situs Web Perusahaan', 
        max_length=255, 
        blank=True, 
        null=True,
        help_text='URL situs web resmi perusahaan.'
    )  
    contact_phone = models.CharField(
        verbose_name='Nomor Telepon Utama',
        max_length=50,
        blank=True,
        null=True,
        help_text='Nomor telepon kantor atau kontak utama perusahaan (misal: +628123456789).'
    )
    whatsapp_number = models.CharField(
        verbose_name='Nomor WhatsApp',
        max_length=50,
        blank=True,
        null=True,
        help_text='Nomor WhatsApp untuk komunikasi (misal: +628123456789).'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Kontak Info untuk {self.company.company_name}"

    class Meta:
        verbose_name = 'Informasi Kontak Perusahaan'
        verbose_name_plural = 'Informasi Kontak Perusahaan'

# === admins/models.py BAGIAN FEEDBACK ===
class Feedback(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='admin_feedbacks',
        verbose_name='Pengguna'
    )
    rating = models.IntegerField(
        verbose_name='Rating Bintang',
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text='Rating dari 1 (terendah) sampai 5 (tertinggi)'
    )
    feedback = models.TextField(_('Umpan Balik'))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Umpan Balik'
        verbose_name_plural = 'Umpan Balik'

    def __str__(self):
        user_info = (self.user.full_name or self.user.email) if self.user else 'Anonim'
        return f"Umpan Balik dari {user_info} - Rating: {self.rating}"