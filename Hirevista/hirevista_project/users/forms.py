# users/forms.py
from django import forms
from admins.models import JobPosting
from .models import users_UploadedCV,UserFeedback 

class users_CVUploadForm(forms.ModelForm):
    class Meta:
        model = users_UploadedCV
        fields = ['cv_file', 'job_requirement']
        widgets = {
            'cv_file': forms.FileInput(attrs={
                'class': 'hidden',
                'id': 'fileElem',
                'accept': '.pdf,.doc,.docx',
            }),
            'job_requirement': forms.Select(attrs={
                'class': 'hv-field mt-1',
                'id': 'job-requirement-select',
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['job_requirement'].queryset = JobPosting.objects.filter(is_active=True)
        self.fields['job_requirement'].empty_label = "Pilih posisi yang dilamar..."

    def clean_cv_file(self):
        cv_file = self.cleaned_data.get('cv_file', False)
        if cv_file:
            if cv_file.size > 5*1024*1024:  # 5MB limit
                raise forms.ValidationError("Ukuran file terlalu besar (maks 5MB)")
            if not cv_file.name.lower().endswith(('.pdf', '.doc', '.docx')):
                raise forms.ValidationError("Format file tidak didukung. Harap unggah file PDF atau Word")
        return cv_file

class FeedbackForm(forms.ModelForm):
    class Meta:
        model = UserFeedback
        fields = ['rating', 'feedback_text']
        widgets = {
            'rating': forms.HiddenInput(attrs={'id': 'feedback-rating'}),
            'feedback_text': forms.Textarea(attrs={
                'class': 'w-full bg-gray-800 border border-gray-700 rounded-lg p-4 text-white mb-4',
                'rows': 4,
                'placeholder': 'Komentar Anda...'
            }),
        }
