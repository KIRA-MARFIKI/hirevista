# settings.py

import logging
import os
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
import dj_database_url

# --- Core Paths ---
# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
# Load environment variables from .env file in the project root
load_dotenv(BASE_DIR / '.env')


# --- Security Configuration ---
# WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-change-this-in-production')

# WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True').lower() in ('true', '1', 't')

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '127.0.0.1,localhost').split(',')


# --- Application Definition ---
INSTALLED_APPS = [
    # Django Core Apps
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',

    # Third-Party Apps
    'widget_tweaks',
    'theme',
    'django_browser_reload',
    'django_celery_results',
    'crispy_forms',
    'crispy_bootstrap5',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
    'allauth.socialaccount.providers.linkedin_oauth2',
    'django_celery_beat',
    'rest_framework',
    'django_filters',
    'corsheaders',

    # Local Apps
    'accounts',
    'admins',
    'users',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'allauth.account.middleware.AccountMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    "django_browser_reload.middleware.BrowserReloadMiddleware",
    'admins.middleware.RoleBasedSessionMiddleware',
]

ROOT_URLCONF = 'hirevista_project.urls'
WSGI_APPLICATION = 'hirevista_project.wsgi.application'


# --- Database Configuration ---
def _build_default_database():
    """Configure PostgreSQL via DATABASE_URL, with safe local SQLite fallback when DEBUG=True."""
    sqlite_cfg = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
    database_url = os.getenv('DATABASE_URL', '').strip()

    def _make_pg_cfg(url: str) -> dict:
        hostname = (urlparse(url).hostname or '').lower()
        ssl_require = hostname not in ('localhost', '127.0.0.1')
        return dj_database_url.config(
            default=url,
            conn_max_age=600,
            ssl_require=ssl_require,
        )

    if not DEBUG:
        return _make_pg_cfg(database_url) if database_url else dj_database_url.config(
            default=os.getenv('DATABASE_URL'),
            conn_max_age=600,
            ssl_require=True,
        )

    use_local_sqlite = os.getenv('USE_LOCAL_SQLITE', '').strip().lower()
    if use_local_sqlite in ('true', '1'):
        return sqlite_cfg
    if use_local_sqlite in ('false', '0'):
        return _make_pg_cfg(database_url)

    if not database_url:
        logging.getLogger(__name__).warning(
            "DATABASE_URL is not configured in DEBUG mode; falling back to local SQLite database."
        )
        return sqlite_cfg

    pg_cfg = _make_pg_cfg(database_url)
    if 'postgresql' not in str(pg_cfg.get('ENGINE', '')).lower():
        return pg_cfg

    try:
        import psycopg2

        options = pg_cfg.get('OPTIONS') or {}
        connect_kwargs = {
            'dbname': pg_cfg.get('NAME'),
            'user': pg_cfg.get('USER'),
            'password': pg_cfg.get('PASSWORD'),
            'host': pg_cfg.get('HOST'),
            'port': pg_cfg.get('PORT') or 5432,
            'connect_timeout': 3,
        }
        if 'sslmode' in options:
            connect_kwargs['sslmode'] = options['sslmode']
        conn = psycopg2.connect(**connect_kwargs)
        conn.close()
        return pg_cfg
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "PostgreSQL connectivity probe failed in DEBUG mode (%s); falling back to local SQLite database.",
            type(exc).__name__,
        )
        return sqlite_cfg


DATABASES = {
    'default': _build_default_database(),
}

# Turso Database Configuration
# Note: Turso uses libsql-client which is not a Django database backend.
# Use libsql-client directly in your code for Turso operations.
# Example:
# from libsql_client import create_client_sync
# conn = create_client_sync(url=os.getenv('TURSO_DATABASE_URL'), auth_token=os.getenv('TURSO_AUTH_TOKEN'))
TURSO_DATABASE_URL = os.getenv('TURSO_DATABASE_URL')
TURSO_AUTH_TOKEN = os.getenv('TURSO_AUTH_TOKEN')

# --- Templates Configuration ---
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                
                'users.context_processors.history_context',
                'admins.context_processors.notifications',
            ],
        },
    },
]


# --- Authentication and Authorization ---
AUTH_USER_MODEL = 'accounts.CustomUser'
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'users:dashboard'
LOGOUT_REDIRECT_URL = 'accounts:login'

# Session configuration to prevent session mixing between admin and user
SESSION_COOKIE_NAME = 'sessionid'
SESSION_COOKIE_PATH = '/'
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_HTTPONLY = True

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# --- Internationalization ---
LANGUAGE_CODE = 'id'
TIME_ZONE = 'Asia/Jakarta'
USE_I18N = True
USE_L10N = True # Deprecated in Django 5.0, but kept for compatibility
USE_TZ = True


# --- Static and Media Files ---
STATIC_URL = '/static/'

# Collect static files from the Tailwind `theme/static` directory and other static directories
STATICFILES_DIRS = [
    path for path in (BASE_DIR / 'static', BASE_DIR / 'theme' / 'static')
    if path == BASE_DIR / 'theme' / 'static' or path.exists()
]

# For production, you'll need to run: python manage.py collectstatic
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'


# --- Third-Party App Settings ---
# Tailwind CSS
TAILWIND_APP_NAME = 'theme'
INTERNAL_IPS = ["127.0.0.1"]
NPM_BIN_PATH = os.getenv('NPM_BIN_PATH', "C:/Program Files/nodejs/npm.cmd")

# Celery (Task Queue)
# Using memory broker for development to avoid Redis version compatibility issues
# To use Redis, set CELERY_BROKER_URL in .env and ensure Redis server is version 6.0+
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'memory://')
CELERY_RESULT_BACKEND = 'django-db' # Using django-celery-results
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TASK_TIME_LIMIT = 300  # 5 minutes
CELERY_TASK_TRACK_STARTED = True
if DEBUG and CELERY_BROKER_URL == 'memory://':
    CELERY_TASK_ALWAYS_EAGER = os.getenv('CELERY_TASK_ALWAYS_EAGER', 'True').lower() in ('true', '1', 'yes')
    CELERY_TASK_EAGER_PROPAGATES = True
else:
    CELERY_TASK_ALWAYS_EAGER = os.getenv('CELERY_TASK_ALWAYS_EAGER', 'False').lower() in ('true', '1', 'yes')
    CELERY_TASK_EAGER_PROPAGATES = False

# Caching
# Using local memory cache for development to avoid Redis version compatibility issues
# To use Redis, uncomment the Redis configuration and ensure Redis server is version 6.0+
if os.getenv('REDIS_URL'):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": os.getenv('REDIS_URL'),
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "unique-snowflake",
        }
    }


# --- Custom Application Settings ---
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
MESSAGE_STORAGE = 'django.contrib.messages.storage.session.SessionStorage'

# File Uploads
MAX_UPLOAD_SIZE = 5 * 1024 * 1024  # 5MB
ALLOWED_EXTENSIONS = ['pdf', 'doc', 'docx']


# --- API Keys Configuration ---
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
BACKUP_GEMINI_API_KEY = os.getenv('BACKUP_GEMINI_API_KEY')
BACKUP1_GEMINI_API_KEY = os.getenv('BACKUP1_GEMINI_API_KEY')
BACKUP2_GEMINI_API_KEY = os.getenv('BACKUP2_GEMINI_API_KEY')

GEMINI_API_KEY_1 = os.getenv('GEMINI_API_KEY_1')
GEMINI_API_KEY_2 = os.getenv('GEMINI_API_KEY_2')
GEMINI_API_KEY_3 = os.getenv('GEMINI_API_KEY_3')
GEMINI_API_KEY_4 = os.getenv('GEMINI_API_KEY_4')
GEMINI_API_KEY_5 = os.getenv('GEMINI_API_KEY_5')

GEMINI_API_KEY_6 = os.getenv('GEMINI_API_KEY_6')
GEMINI_API_KEY_7 = os.getenv('GEMINI_API_KEY_7')

TOGETHER_API_KEY = os.getenv('TOGETHER_API_KEY')
BACKUP_TOGETHER_API_KEY = os.getenv('BACKUP_TOGETHER_API_KEY')
BACKUP1_TOGETHER_API_KEY = os.getenv('BACKUP1_TOGETHER_API_KEY')
BACKUP2_TOGETHER_API_KEY = os.getenv('BACKUP2_TOGETHER_API_KEY')

TOGETHER_API_KEY1 = os.getenv('TOGETHER_API_KEY1')
BACKUP_TOGETHER_API_KEY1 = os.getenv('BACKUP_TOGETHER_API_KEY1')
TOGETHER_API_KEY2 = os.getenv('TOGETHER_API_KEY2')
BACKUP_TOGETHER_API_KEY2 = os.getenv('BACKUP_TOGETHER_API_KEY2')
TOGETHER_API_KEY3 = os.getenv('TOGETHER_API_KEY3')
BACKUP_TOGETHER_API_KEY3 = os.getenv('BACKUP_TOGETHER_API_KEY3')
TOGETHER_API_KEY4 = os.getenv('TOGETHER_API_KEY4')
BACKUP_TOGETHER_API_KEY4 = os.getenv('BACKUP_TOGETHER_API_KEY4')

# NER Keys
NER_PP_EY1 = os.getenv('NER_pp_ey1')  # ✅ Aktif
NER_PP_EY2 = os.getenv('NER_pp_ey2')  # ✅ Aktif
NER_PP_EY3 = os.getenv('NER_pp_ey3')  # ✅ Aktif


# --- Logging Configuration ---
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
        'users_format': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'users_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'encoding': 'utf-8',
            'filename': os.path.join(BASE_DIR, 'users', 'x_test_user_run.log'),
            'maxBytes': 1024 * 1024 * 5,  # 5 MB
            'backupCount': 2,
            'formatter': 'users_format',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': True,
        },
        'users': { # Logger khusus untuk aplikasi 'users'
            'handlers': ['console', 'users_file'],
            'level': 'INFO',
            'propagate': False, # Jangan teruskan ke logger 'django'
        },
    },
}