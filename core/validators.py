"""Validadores genéricos para campos de archivos e imágenes.

Define funciones de validación reutilizables, como el control de
tamaño máximo (256 KB) y extensiones permitidas para imágenes.
"""

import os
import re

from django.core.exceptions import ValidationError


def validator_file_image(value):
    """
    Validador para archivos de imagen con tamaño máximo de 256Kb.
    """
    limit = 256 * 1024     # de bits
    ext = os.path.splitext(value.name)[1]
    file = os.path.basename(value.name)
    namefile = os.path.splitext(file)[0]
    special_character = re.fullmatch('[A-Za-z0-9_!-]+', namefile)
    valid_extensions = ['.jpeg', '.jpg', '.png', '.svg']
    if not ext.lower() in valid_extensions:
        raise ValidationError('Subir imagenes solamente con extensión .jpg, .png o .svg y tamaño máximo de 256Kb')
    if value.size > limit:
        raise ValidationError('Archivo demasiado grande. El tamaño no debe exceder los 256Kb.')
    if not special_character:
        raise ValidationError('El nombre del archivo debe ser alfanumérico sin caracteres especiales #@.,!*')


# Validador tamaño de imágenes de 256Kb
def validator_file_image_user(value):
    """
    Validador para imágenes de usuario con tamaño máximo de 256Kb.
    """
    limit = 256 * 1024     # de bits
    ext = os.path.splitext(value.name)[1]
    valid_extensions = ['.jpeg', '.jpg', '.png', '.svg']
    if not ext.lower() in valid_extensions:
        raise ValidationError('Subir imágenes solamente con extensión .jpg, .png o .svg y tamaño máximo de 256Kb')
    if value.size > limit:
        raise ValidationError('Archivo demasiado grande. El tamaño no debe exceder los 256Kb.')


DOCUMENT_EXTENSIONS = ['.pdf', '.doc', '.docx', '.jpg', '.jpeg', '.png']
IMAGE_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp']


def validator_document_file(value):
    """Valida documentos de soporte: extensión permitida y máximo 10 MB."""
    if not value:
        return
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in DOCUMENT_EXTENSIONS:
        raise ValidationError(
            'Solo se permiten archivos PDF, DOC, DOCX, JPG, JPEG o PNG.')
    if value.size > 10 * 1024 * 1024:
        raise ValidationError('El archivo no debe superar los 10 MB.')


def validator_image_upload(value):
    """Valida imágenes subidas: extensión permitida y máximo 5 MB."""
    if not value:
        return
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise ValidationError('Solo se permiten imágenes JPG, JPEG, PNG o WEBP.')
    if value.size > 5 * 1024 * 1024:
        raise ValidationError('La imagen no debe superar los 5 MB.')
