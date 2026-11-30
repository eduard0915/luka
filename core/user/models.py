"""Modelos de datos para la gestión de usuarios, competencias y capacitaciones."""

import os
import uuid

from crum import get_current_request
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify
from django.utils.timezone import localtime

from core.validators import validator_document_file, validator_file_image_user
from core.laboratory.models import Laboratory
from luka.settings import STATIC_URL


def validator_file_image(value):
    """Valida que el archivo subido sea una imagen con extensión .jpg, .png o .svg y no supere los 256Kb."""
    limit = 256 * 1024     # de bits
    ext = os.path.splitext(value.name)[1]
    valid_extensions = ['.jpeg', '.jpg', '.png', '.svg']
    if not ext.lower() in valid_extensions:
        raise ValidationError('Subir imágenes solamente con extensión .jpg, .png o .svg y tamaño máximo de 256Kb')
    if value.size > limit:
        raise ValidationError('Archivo demasiado grande. El tamaño no debe exceder los 256Kb.')


# Usuarios
class User(AbstractUser):
    """Modelo que representa un usuario del sistema, extendiendo AbstractUser con campos adicionales."""
    cedula = models.CharField(max_length=15, null=True, blank=True, unique=False, verbose_name='Cédula')
    cargo = models.CharField(max_length=50, null=True, blank=True, verbose_name='Cargo')
    email_person = models.EmailField(null=True, blank=True, verbose_name='Email Personal')
    cellphone = models.CharField(max_length=10, null=True, blank=True, verbose_name='N° Celular')
    address_user = models.CharField(max_length=50, null=True, blank=True, verbose_name='Dirección')
    date_birth = models.DateField(null=True, blank=True, verbose_name='Fecha de Nacimiento')
    photo = models.ImageField(
        upload_to='user/%Y%m%d', null=True, blank=True, verbose_name='Foto', validators=[validator_file_image_user])
    slug = models.SlugField(unique=True, null=False, blank=False)
    laboratory = models.ForeignKey(Laboratory, on_delete=models.CASCADE, verbose_name='Laboratorio', null=True, blank=True)
    notification_email_oss = models.BooleanField(default=False, verbose_name='Notificación Resultados OOS')

    def __init__(self, *args, **kwargs):
        """Inicializa el usuario guardando la contraseña original para detectar cambios."""
        super(User, self).__init__(*args, **kwargs)
        self.original_password = self.password

    def __str__(self):
        """Retorna el nombre completo y el cargo del usuario."""
        return str(self.get_full_name()) + ', ' + str(self.cargo)

    def get_image(self):
        """Retorna la URL de la foto del usuario o una imagen por defecto si no tiene."""
        if self.photo:
            return self.photo.url
        return '{}{}'.format(STATIC_URL, 'img/default-avatar.png')

    @property
    def active_laboratory(self):
        """Retorna el laboratorio activo de la sesión o, por defecto, el asignado al usuario.

        El middleware ``ActiveLaboratoryMiddleware`` establece el laboratorio activo
        en el request. Para los Administradores puede ser uno seleccionado en el
        header; para el resto de usuarios siempre es el laboratorio asignado.
        """
        request = get_current_request()
        if request is not None:
            request_user = getattr(request, 'user', None)
            if getattr(request_user, 'pk', None) == self.pk:
                active_laboratory = getattr(request, 'active_laboratory', None)
                if active_laboratory is not None:
                    return active_laboratory
        return self.laboratory

    def save(self, *args, **kwargs):
        """Guarda el usuario generando un slug y manteniendo el historial de contraseñas."""
        if not self.slug:
            self.slug = slugify(str(uuid.uuid4()))
        if self.username is not int:
            self.username = self.username.lower()

        is_new = self._state.adding
        password_changed = bool(self.id and self._password_has_been_changed())
        previous_password = self.original_password if password_changed else None

        super().save(*args, **kwargs)

        if password_changed:
            if previous_password:
                PasswordHistoryUser.remember_password(self, password=previous_password)
            PasswordHistoryUser.remember_password(self, password=self.password)
            self.original_password = self.password
        elif is_new:
            PasswordHistoryUser.remember_password(self, password=self.password)
        elif not PasswordHistoryUser.objects.filter(username=self).exists():
            # Usuarios creados antes de existir el historial: registra la fecha base.
            PasswordHistoryUser.remember_password(self, password=self.password)

    def _password_has_been_changed(self):
        """Verifica si la contraseña del usuario ha sido modificada."""
        return self.original_password != self.password


# Histórico de Contraseñas utilizadas
class PasswordHistoryUser(models.Model):
    """Modelo que almacena el historial de contraseñas utilizadas por cada usuario."""
    username = models.ForeignKey(User, on_delete=models.CASCADE)
    old_pass = models.CharField(max_length=128)
    pass_date = models.DateTimeField()

    @classmethod
    def remember_password(cls, user, password=None, pass_date=None):
        """Registra una contraseña (por defecto la actual) en el historial del usuario."""
        if user:
            cls(
                username=user,
                old_pass=password or user.password,
                pass_date=pass_date or localtime(),
            ).save()


# Competencias
class Competence(models.Model):
    """Modelo que representa una competencia o certificación obtenida por un usuario."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, unique=True, editable=False)
    description_competence = models.CharField(max_length=200, verbose_name='Descripción')
    institution = models.CharField(max_length=200, verbose_name='Institución')
    date_competence = models.DateField(verbose_name='Fecha Certificación')
    support_competence = models.FileField(upload_to='competence/%Y%m%d', verbose_name='Soporte', validators=[validator_document_file])
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='')

    def __str__(self):
        """Retorna la descripción de la competencia."""
        return str(self.description_competence)

    class Meta:
        verbose_name = 'Competence'
        verbose_name_plural = 'Competences'
        db_table = 'Competence'


# Capacitaciones
class Training(models.Model):
    """Modelo que representa una capacitación recibida por un usuario."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, unique=True, editable=False)
    description_training = models.CharField(max_length=120, verbose_name='Capacitación')
    training_by = models.CharField(max_length=200, verbose_name='Realizado por')
    date_training = models.DateField(verbose_name='Fecha')
    date_training_expire = models.DateField(verbose_name='Fecha de Vencimiento')
    date_training_alert = models.DateField(verbose_name='Alerta Vence Capacitación')
    training_status = models.CharField(max_length=30, verbose_name='Estado', default='Vigente')
    support_training = models.FileField(upload_to='support_training/%Y%m%d', verbose_name='Soporte', validators=[validator_document_file])
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='')

    def __str__(self):
        """Retorna la descripción de la capacitación."""
        return str(self.description_training)

    class Meta:
        verbose_name = 'Training'
        verbose_name_plural = 'Trainings'
        db_table = 'Training'
