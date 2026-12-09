# accounts/forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import Company, CustomUser, Role, Gender
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.forms import AuthenticationForm
from datetime import date

class UserRegistrationForm(UserCreationForm):
    full_name = forms.CharField(
        label=_("Nama Lengkap"),
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-indigo-500',
            'placeholder': _('Nama Lengkap')
        })
    )
    email = forms.EmailField(
        label=_("Email"),
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-indigo-500',
            'placeholder': _('Alamat Email')
        })
    )
    gender = forms.ChoiceField(
        label=_("Jenis Kelamin"),
        choices=[('', _('Pilih Jenis Kelamin'))] + list(Gender.choices),
        required=False,
        widget=forms.Select(attrs={
            'class': 'w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-indigo-500'
        })
    )
    date_of_birth = forms.DateField(
        label=_("Tanggal Lahir"),
        required=False,
        initial=date.today(),
        widget=forms.DateInput(attrs={
            'class': 'w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-indigo-500',
            'type': 'date',
            'placeholder': _('Pilih Tanggal Lahir')
        })
    )
    password1 = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-indigo-500',
            'placeholder': _('Password')
        }),
    )
    password2 = forms.CharField(
        label=_("Confirm Password"),
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-indigo-500',
            'placeholder': _('Confirm Password')
        }),
    )
    error_messages = {
        'password_mismatch': _('Kata sandi tidak cocok.'),
    }

    class Meta:
        model = CustomUser
        fields = ('full_name', 'email', 'gender', 'date_of_birth', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.full_name = self.cleaned_data['full_name']
        user.email = self.cleaned_data['email']
        user.gender = self.cleaned_data.get('gender')
        user.date_of_birth = self.cleaned_data.get('date_of_birth')
        user.role = Role.USER   
        if commit:
            user.save()
        return user

    def clean_email(self):
        email = self.cleaned_data['email']
        if CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError(_('Email sudah terdaftar.'))
        return email

# Form untuk admin
class AdminRegistrationForm(UserCreationForm):
    full_name = forms.CharField(max_length=100, label=_("Nama Lengkap"))
    email = forms.EmailField(label=_("Email"))
    company_name = forms.CharField(max_length=100, required=False, label=_("Nama Perusahaan"))
    description = forms.CharField(max_length=255, required=False, label=_("Deskripsi Perusahaan"), widget=forms.Textarea)

    class Meta:
        model = CustomUser
        fields = ('full_name', 'email', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.full_name = self.cleaned_data['full_name']
        user.email = self.cleaned_data['email']
        user.role = Role.COMPANY_ADMIN

        if commit:
            user.save()
            if self.cleaned_data.get('company_name'):
                company = Company.objects.create(
                    company_name=self.cleaned_data['company_name'],
                    description=self.cleaned_data.get('description', '')
                )
                user.company = company
                user.save()
        return user

    def clean_company_name(self):
        company_name = (self.cleaned_data.get('company_name') or '').strip()
        if company_name and Company.objects.filter(company_name__iexact=company_name).exists():
            raise forms.ValidationError(_('Nama perusahaan sudah terdaftar.'))
        return company_name

    def clean_email(self):
        email = self.cleaned_data['email']
        if CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError(_('Email sudah terdaftar.'))
        return email

class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        label=_("Email"),
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-4 py-3 bg-gray-800 border border-gray-600 rounded text-white focus:outline-none focus:ring-2 focus:ring-indigo-400',
            'placeholder': 'Alamat Email'
        })
    )
    password = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 bg-gray-800 border border-gray-600 rounded text-white focus:outline-none focus:ring-2 focus:ring-indigo-400',
            'placeholder': 'Password'
        })
    )