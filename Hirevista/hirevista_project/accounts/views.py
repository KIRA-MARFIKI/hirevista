# accounts/views.py
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth import get_user_model
from django.shortcuts import render, redirect
from django.contrib import messages
from .forms import UserRegistrationForm, AdminRegistrationForm, LoginForm
from .models import CustomUser, Company, Role
from django.utils.translation import gettext_lazy as _

User = get_user_model()

def login_view(request):
    # Jika user sudah login, arahkan ke halaman sesuai rolenya
    if request.user.is_authenticated:
        return redirect_after_login(request.user)

    form = LoginForm(request, data=request.POST or None)

    if request.method == 'POST':
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            messages.success(request, _('Login berhasil!'))
            return redirect_after_login(user)
        else:
            messages.error(request, _('Email atau kata sandi Anda salah. Harap coba lagi.'))

    return render(request, 'accounts/login.html', {'form': form})

def signup_view(request):
    # Redirect jika user sudah login
    if request.user.is_authenticated:
        return redirect_after_login(request.user)

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = Role.USER 
            user.save()
            messages.success(request, _('Registrasi berhasil! Silakan login.'))
            return redirect('accounts:login')
        else:
            print(form.errors)
            messages.error(request, _('Terdapat kesalahan pada form. Silakan cek kembali.'))
    else:
        form = UserRegistrationForm() 

    return render(request, 'accounts/signup.html', {'form': form})

def admins_form(request):
    if request.user.is_authenticated:
        return redirect_after_login(request.user)

    if request.method == 'POST':
        form = AdminRegistrationForm(request.POST)
        if form.is_valid():
            company_name = (form.cleaned_data.get('company_name') or '').strip()
            if company_name and Company.objects.filter(company_name__iexact=company_name).exists():
                form.add_error('company_name', _('Nama perusahaan sudah terdaftar.'))
                messages.error(request, _('Nama perusahaan sudah terdaftar.'))
            else:
                user = form.save(commit=False)
                user.role = Role.COMPANY_ADMIN
                if company_name:
                    company = Company.objects.create(
                        company_name=company_name,
                        description=form.cleaned_data.get('description', ''),
                    )
                    user.company = company
                user.save()

                messages.success(request, _('Pendaftaran berhasil! Silakan login.'))
                return redirect('accounts:login')
        else:
            messages.error(request, _('Terdapat kesalahan pada form. Silakan cek kembali.'))
    else:
        form = AdminRegistrationForm()
    return render(request, 'accounts/admins_form.html', {'form': form})


def redirect_after_login(user):
    if not hasattr(user, 'role'):
        return redirect('users:dashboard')
    if user.role == Role.SUPER_ADMIN or user.is_superuser:
        return redirect('admins:dashboard')
    elif user.role == Role.COMPANY_ADMIN:
        return redirect('admins:dashboard')
    else:
        return redirect('users:dashboard')

def logout_view(request):
    auth_logout(request)
    messages.success(request, _('Anda telah logout!'))
    return redirect('accounts:login')