"""Formularios de la aplicación de inicio de sesión.

Define el formulario de validación de correo electrónico para
la recuperación de contraseñas y el formulario de autenticación
con mensajes de error personalizados.
"""  # noqa: E501

from urllib.parse import urlparse

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError

LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 300


class LoginAuthenticationForm(AuthenticationForm):
    """Formulario de autenticación con mensajes de error diferenciados
    para usuario inexistente y usuario inactivo."""

    error_messages = {
        'invalid_login': 'Usuario y/o Contraseña Incorrectos',
    }

    def _throttle_key(self, username):
        """Clave de intentos fallidos por usuario e IP."""
        remote_addr = self.request.META.get('REMOTE_ADDR', 'desconocida')
        return f'login-attempts:{remote_addr}:{(username or "").strip().lower()}'

    def clean(self):
        username = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')

        if username is not None and password:
            key = self._throttle_key(username)
            attempts = cache.get(key, 0)
            if attempts >= LOGIN_MAX_ATTEMPTS:
                raise ValidationError(
                    'Demasiados intentos fallidos. Intente de nuevo en unos minutos.',
                    code='throttled',
                )

            self.user_cache = authenticate(
                self.request, username=username, password=password
            )
            if self.user_cache is None:
                # Mensaje genérico: no revelar si el usuario existe o está inactivo.
                cache.set(key, attempts + 1, LOGIN_LOCKOUT_SECONDS)
                raise ValidationError(
                    self.error_messages['invalid_login'],
                    code='invalid_login',
                )

            cache.delete(key)

        return self.cleaned_data


class EmailValidationForgotPassword(PasswordResetForm):
    """Formulario de restablecimiento que no revela si un correo existe."""

    def save(self, domain_override=None,
             subject_template_name='resetpwd_subject.txt',
             email_template_name='resetpwd_email.html',
             use_https=False, token_generator=default_token_generator,
             from_email=None, request=None, html_email_template_name=None,
             extra_email_context=None):
        """Envía el correo usando el dominio configurado, no el Host de la petición."""
        site_url = urlparse(settings.SITE_URL or '')
        domain_override = domain_override or site_url.netloc
        use_https = use_https or site_url.scheme == 'https'
        return super().save(
            domain_override=domain_override,
            subject_template_name=subject_template_name,
            email_template_name=email_template_name,
            use_https=use_https,
            token_generator=token_generator,
            from_email=from_email,
            request=request,
            html_email_template_name='resetpwd_email.html',
            extra_email_context=extra_email_context,
        )
