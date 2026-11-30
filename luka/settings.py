"""Configuración principal del proyecto Django Luka LIS.

Define las aplicaciones instaladas, middleware, base de datos,
archivos estáticos, medios, correo electrónico, sesiones,
almacenamiento S3 y demás parámetros del entorno.
"""

import hashlib
import os
import sys
from pathlib import Path

import dj_database_url
from decouple import config
from django.core.exceptions import ImproperlyConfigured

from django.contrib.messages import constants as message_constants

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config('SECRET_KEY')

# decouple devuelve strings: sin cast=bool, "False" sería truthy.
DEBUG = config('DEBUG', default=False, cast=bool)


def _csv_setting(name, default):
    """Convierte una variable separada por comas en una lista no vacía."""
    raw = config(name, default=default)
    items = [item.strip().rstrip('/') for item in raw.split(',') if item.strip()]
    if items:
        return items
    return [item.strip().rstrip('/') for item in default.split(',') if item.strip()]


# En producción defina ALLOWED_HOSTS con los dominios exactos del servicio.
ALLOWED_HOSTS = _csv_setting(
    'ALLOWED_HOSTS',
    '127.0.0.1,localhost,.run.app,.padlims.cloud',
)

# Bloquea el arranque en producción si aún se usa la SECRET_KEY que quedó
# expuesta en el historial de Git. En desarrollo se permite para no romper
# entornos locales, pero debe rotarse igualmente.
_LEAKED_SECRET_SHA256 = 'f16a75d0beaa566610e7f472450d972936fbb1d492a04f991b50ba77b145e756'
if hashlib.sha256(SECRET_KEY.encode()).hexdigest() == _LEAKED_SECRET_SHA256:
    raise ImproperlyConfigured(
        'SECRET_KEY comprometida: genere una nueva antes de desplegar en producción.'
    )

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    # Third party
    'import_export',
    # Apps
    'core.user',
    'core.start',
    'core.login',
    'core.home',
    'core.company',
    'core.reagent',
    'core.solution',
    'core.laboratory',
    'core.equipment',
    'core.product',
    'core.analytical_method',
    'core.sampling',
    'core.condition',
    'core.observation',
    'core.report',
    # Libs
    'widget_tweaks',
    'django_password_history',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'crum.CurrentRequestUserMiddleware',
    'core.middleware.ActiveLaboratoryMiddleware',
]

ROOT_URLCONF = 'luka.urls'

INTERNAL_IPS = ["127.0.0.1", 'localhost']

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')]
        ,
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.extras_processor',
            ],
            'builtins': [
                'templatetags.path_helpers',
                'templatetags.custom_filters',
            ],
        },
    },
]

WSGI_APPLICATION = 'luka.wsgi.application'

# Database
DATABASES = {
    'default': dj_database_url.config(
        default=config('DATABASE_URL'),
        conn_max_age=600,
        conn_health_checks=True,
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'es-co'

TIME_ZONE = 'America/Bogota'

USE_I18N = True

USE_L10N = True

USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = '/static/'

STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

AUTH_USER_MODEL = 'user.User'

STATICFILES_DIRS = [
    os.path.join(BASE_DIR, 'static'),
]

LOGIN_REDIRECT_URL = '/start/'

LOGOUT_REDIRECT_URL = '/login/'

LOGIN_URL = '/login/'

# Base URL (dominio) para construir enlaces absolutos en correos
SITE_URL = config('SITE_URL', default='http://localhost:8000') or 'http://localhost:8000'

# Email configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = config('EMAIL_HOST')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_HOST_USER = config('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = config('MAIL_PASSWORD')
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL')

MEDIA_ROOT = os.path.join(BASE_DIR, 'media/')

MEDIA_URL = config('MEDIA_URL', default='') or config('MEDIA', default='/media/')

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

MESSAGE_TAGS = {
    message_constants.DEBUG: 'debug',
    message_constants.INFO: 'info',
    message_constants.SUCCESS: 'success',
    message_constants.WARNING: 'warning',
    message_constants.ERROR: 'danger',
}

TIME_PASSWORD_EXPIRE = 90

# access with url from cloud run service
# En producción defina CSRF_TRUSTED_ORIGINS con los orígenes exactos del servicio.
CSRF_TRUSTED_ORIGINS = _csv_setting(
    'CSRF_TRUSTED_ORIGINS',
    'http://127.0.0.1:8000,http://localhost:8000,https://*.run.app,https://*.padlims.cloud',
)

# CORS no está habilitado (no hay paquete corsheaders). Se conserva la variable
# solo por compatibilidad de despliegue.
CORS_ORIGIN_WHITELIST = [
    'http://localhost:8000',
    'http://*.padlims.cloud',
]

# Conexión AWS S3
STORAGES = {
    'default': {'BACKEND': 'luka.storages.MediaStore'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
AWS_ACCESS_KEY_ID = config('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = config('AWS_SECRET_ACCESS_KEY')
AWS_STORAGE_BUCKET_NAME = config('BUCKET')
AWS_S3_REGION_NAME = config('REGION_NAME')
REGION_NAME = config('REGION_NAME')
AWS_S3_FILE_OVERWRITE = False
AWS_DEFAULT_ACL = None

# Configuración de sesiones
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_AGE = 1209600  # 2 semanas en segundos
SESSION_COOKIE_SECURE = config('SESSION_COOKIE_SECURE', default=not DEBUG, cast=bool)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

# Seguridad HTTPS / proxies
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
# Se activa explícitamente en el entorno de producción (ver docker-compose.dokploy.yml).
TESTING = 'test' in sys.argv
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=not DEBUG and not TESTING, cast=bool)
CSRF_COOKIE_SECURE = config('CSRF_COOKIE_SECURE', default=not DEBUG, cast=bool)
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = 'Lax'
SECURE_HSTS_SECONDS = config('SECURE_HSTS_SECONDS', default=0 if (DEBUG or TESTING) else 3600, cast=int)
SECURE_HSTS_INCLUDE_SUBDOMAINS = config(
    'SECURE_HSTS_INCLUDE_SUBDOMAINS', default=not DEBUG and not TESTING, cast=bool)
SECURE_HSTS_PRELOAD = config(
    'SECURE_HSTS_PRELOAD', default=not DEBUG and not TESTING, cast=bool)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'

# Vigencia del enlace de restablecimiento de contraseña (1 hora).
PASSWORD_RESET_TIMEOUT = config('PASSWORD_RESET_TIMEOUT', default=3600, cast=int)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'filters': {
        'skip_well_known_not_found': {
            '()': 'django.utils.log.CallbackFilter',
            'callback': lambda record: not (
                record.levelname == 'WARNING' and 
                'Not Found: /.well-known/appspecific/com.chrome.devtools.json' in record.getMessage()
            ),
        },
    },
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'WARNING',
            'class': 'logging.FileHandler',
            'filename': 'django_errors.log',
            'formatter': 'verbose',
            'filters': ['skip_well_known_not_found'],
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file'],
            'level': 'WARNING',
            'propagate': True,
        },
    },
}
