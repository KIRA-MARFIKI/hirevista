# admins/forms.py
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from accounts.models import Company, CustomUser
from .models import JobPosting, CVUpload,CompanyContactInfo,Feedback
import os

class JobPostingForm(forms.ModelForm):
    class Meta:
        model = JobPosting
        fields = [
            'company', 'title', 'department', 'salary', 'salary_type', 
            'job_type', 'experience_level', 'gender', 'education_level', 
            'age_requirement', 'location', 'requirements', 'description', 
            'active_duration', 'match_threshold', 'is_active'
        ]
        widgets = {
            'salary': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'active_duration': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 365}),
            'match_threshold': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'requirements': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'location': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }
        help_texts = {
            'salary': _("Kosongkan jika gaji bersifat rahasia atau negosiasi."),
            'department': _("Contoh: Teknologi, Pemasaran, Sumber Daya Manusia."),
            'active_duration': _("Durasi lowongan aktif dalam hari (1-365 hari)."),
            'match_threshold': _("Persentase minimal kecocokan CV dengan lowongan (0-100%)."),
        }
        error_messages = {
            'title': {'required': _("Judul posisi tidak boleh kosong.")},
            'location': {'required': _("Lokasi pekerjaan tidak boleh kosong.")},
            'requirements': {'required': _("Syarat & Kualifikasi tidak boleh kosong.")},
            'description': {'required': _("Deskripsi pekerjaan tidak boleh kosong.")},
            'active_duration': {'required': _("Durasi aktif tidak boleh kosong.")},
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        if user:
            if not user.is_super_admin:
                self.fields['company'].queryset = Company.objects.filter(pk=user.company_id)
                if user.company:
                    self.fields['company'].initial = user.company
                    self.fields['company'].widget = forms.HiddenInput()
            else:
                self.fields['company'].queryset = Company.objects.all()
        
        for field_name, field in self.fields.items():
            if not isinstance(field.widget, (forms.HiddenInput, forms.CheckboxInput)):
                field.widget.attrs.setdefault('class', 'form-control')

    def clean_salary(self):
        salary = self.cleaned_data.get('salary')
        if salary is not None and salary < 0:
            raise ValidationError(_("Nominal gaji tidak boleh negatif."))
        return salary
    
    def clean_active_duration(self):
        active_duration = self.cleaned_data.get('active_duration')
        if active_duration is not None:
            if active_duration < 1 or active_duration > 365:
                raise ValidationError(_("Durasi aktif harus antara 1 dan 365 hari."))
        return active_duration
    
    def clean_match_threshold(self):
        match_threshold = self.cleaned_data.get('match_threshold')
        if match_threshold is not None:
            if match_threshold < 0 or match_threshold > 100:
                raise ValidationError(_("Batas kecocokan harus antara 0 dan 100%."))
        return match_threshold
    
    def clean_age_requirement(self):
        age_requirement = self.cleaned_data.get('age_requirement')
        if age_requirement:
            age_requirement = age_requirement.strip()
            
            # Parse age requirement - can be single value or range
            # Examples: "20", "20-30", "20 - 30"
            if '-' in age_requirement:
                # Range format: "20-30" or "20 - 30"
                parts = [p.strip() for p in age_requirement.split('-')]
                if len(parts) == 2:
                    try:
                        min_age = int(parts[0])
                        max_age = int(parts[1])
                        
                        if min_age < 0 or max_age < 0:
                            raise ValidationError(_("Umur tidak boleh negatif."))
                        
                        if min_age > max_age:
                            raise ValidationError(_("Umur minimum tidak boleh lebih besar dari umur maksimum."))
                        
                        if max_age > 100:
                            raise ValidationError(_("Umur maksimum tidak boleh lebih dari 100 tahun."))
                        
                        # Return normalized format
                        return f"{min_age}-{max_age}"
                    except ValueError:
                        raise ValidationError(_("Format umur tidak valid. Gunakan format '20' atau '20-30'."))
                else:
                    raise ValidationError(_("Format umur tidak valid. Gunakan format '20' atau '20-30'."))
            else:
                # Single value format: "20" (minimum age)
                try:
                    age = int(age_requirement)
                    
                    if age < 0:
                        raise ValidationError(_("Umur tidak boleh negatif."))
                    
                    if age > 100:
                        raise ValidationError(_("Umur tidak boleh lebih dari 100 tahun."))
                    
                    # Return as is - this represents minimum age
                    return age_requirement
                except ValueError:
                    raise ValidationError(_("Format umur tidak valid. Gunakan format '20' atau '20-30'."))
        
        return age_requirement

class CVUploadForm(forms.ModelForm):
    class Meta:
        model = CVUpload
        fields = ['file'] 
        widgets = {
            'file': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': ','.join([f'.{ext}' for ext in settings.ALLOWED_EXTENSIONS])
            }),
        }
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None) 
        super().__init__(*args, **kwargs)
    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            if file.size > settings.MAX_UPLOAD_SIZE:
                size_in_mb = settings.MAX_UPLOAD_SIZE / (1024 * 1024)
                raise ValidationError(
                    _("Ukuran file tidak boleh melebihi %(size).1f MB.") % {'size': size_in_mb}
                )
        return file

class UserProfileForm(forms.ModelForm):
    """Form untuk mengedit profil pengguna (full_name, email)."""
    class Meta:
        model = CustomUser
        fields = ['full_name', 'email']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            field.widget.attrs.setdefault('class', 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-indigo-500 focus:border-transparent')

class CompanyCoreInfoForm(forms.ModelForm):
    """Form untuk mengedit nama dan deskripsi perusahaan (dari model Company)."""
    class Meta:
        model = Company
        fields = ['company_name', 'description', 'address']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'address': forms.Textarea(attrs={'rows': 3}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            field.widget.attrs.setdefault('class', 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-indigo-500 focus:border-transparent')

class CompanyContactInfoForm(forms.ModelForm):
    """Form untuk mengedit informasi kontak perusahaan (dari model CompanyContactInfo)."""
    class Meta:
        model = CompanyContactInfo
        fields = ['website_url', 'contact_phone', 'whatsapp_number']
        widgets = {
            'website_url': forms.URLInput(attrs={'placeholder': 'https://www.contoh.com'}),
            
            'contact_phone': forms.TextInput(attrs={'placeholder': '+628123456789'}),
            'whatsapp_number': forms.TextInput(attrs={'placeholder': '+628123456789'}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            field.widget.attrs.setdefault('class', 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-indigo-500 focus:border-transparent')

class FeedbackForm(forms.ModelForm):
    """Form untuk mengirim umpan balik dari admin."""
    class Meta:
        model = Feedback
        fields = ['rating', 'feedback']
        widgets = {
            'feedback': forms.Textarea(attrs={
                'class': 'w-full bg-gray-800 border border-gray-700 rounded-lg p-4 text-white mb-4',
                'rows': 4,
                'placeholder': 'Komentar Anda...'
            }),
            'rating': forms.HiddenInput()
        }

class AdminCVUploadForm(forms.ModelForm):
    """Form khusus untuk admin mengunggah CV."""
    class Meta:
        model = CVUpload
        fields = ['file']
        widgets = {
            'file': forms.FileInput(attrs={
                'class': 'block w-full text-sm text-gray-900 border border-gray-300 rounded-lg cursor-pointer bg-gray-50 dark:text-gray-400 focus:outline-none dark:bg-gray-700 dark:border-gray-600 dark:placeholder-gray-400',
                'accept': '.pdf,.docx,.doc'
            })
        }
        help_texts = {
            'file': 'Unggah file CV (PDF atau DOCX)'
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

    def clean_file(self):
        file = self.cleaned_data.get('file', False)
        if file:
            if file.size > 5 * 1024 * 1024:  # 5MB limit
                raise forms.ValidationError("Ukuran file terlalu besar. Maksimal 5MB.")
            
            # Validasi tipe file (selaras dengan FileExtensionValidator di CVUpload.file)
            valid_extensions = ['.pdf', '.docx', '.doc']
            ext = os.path.splitext(file.name)[1].lower()
            if ext not in valid_extensions:
                raise forms.ValidationError("Format file tidak didukung. Gunakan file PDF atau DOCX.")
            
            # Validasi nama file
            if len(file.name) > 100:
                raise forms.ValidationError("Nama file terlalu panjang. Maksimal 100 karakter.")
            
            return file
        raise forms.ValidationError("Tidak ada file yang dipilih.")
