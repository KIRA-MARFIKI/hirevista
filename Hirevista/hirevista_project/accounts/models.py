# accounts/models.py
from django.contrib.auth.models import AbstractUser, BaseUserManager, PermissionsMixin
from django.db import models

class UserManager(BaseUserManager):
    def _create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'super_admin')

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)

class Company(models.Model):
    company_name = models.CharField(max_length=255, verbose_name='Nama Perusahaan',unique=True)
    description = models.TextField(blank=True, verbose_name='Deskripsi Perusahaan')
    address = models.TextField(blank=True, verbose_name='Alamat Perusahaan')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.company_name

    class Meta:
        verbose_name = 'Perusahaan'
        verbose_name_plural = 'Perusahaan'

class Role(models.TextChoices):
    SUPER_ADMIN = 'super_admin', 'Super Admin'
    COMPANY_ADMIN = 'company_admin', 'Company Admin'
    USER = 'user', 'User'

class Gender(models.TextChoices):
    MALE = 'pria', 'Pria'
    FEMALE = 'wanita', 'Wanita'

class CustomUser(AbstractUser, PermissionsMixin):
    # Remove unused fields if not required
    username = None
    first_name = None
    last_name = None
    
    # Use more semantic field names
    full_name = models.CharField(max_length=255, verbose_name='Nama Lengkap')
    email = models.EmailField(unique=True, verbose_name='Alamat Email')
    gender = models.CharField(
        max_length=10,
        choices=Gender.choices,
        blank=True,
        null=True,
        verbose_name='Jenis Kelamin'
    )
    date_of_birth = models.DateField(
        blank=True,
        null=True,
        verbose_name='Tanggal Lahir'
    )
    role = models.CharField(
        max_length=20,  # Increased length for safety
        choices=Role.choices,
        default=Role.USER,
        verbose_name='Peran Pengguna'
    )
    address = models.TextField(blank=True, null=True, verbose_name='Alamat')
    company = models.ForeignKey(
        Company,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
        verbose_name='Perusahaan'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']  # Capitalization fixed

    objects = UserManager()

    def __str__(self):
        return self.email

    # Property based methods
    @property
    def is_super_admin(self):
        return self.role == Role.SUPER_ADMIN

    @property
    def is_company_admin(self):
        return self.role == Role.COMPANY_ADMIN

    @property
    def is_regular_user(self):
        return self.role == Role.USER

    class Meta:
        verbose_name = 'Pengguna'
        verbose_name_plural = 'Pengguna'
        permissions = [
            ("can_manage_company", "Can manage company"),
        ]       
