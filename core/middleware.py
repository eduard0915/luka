"""Middlewares globales para Luka LIS.

Define el middleware que resuelve el laboratorio activo del usuario. Para los
Administradores el laboratorio puede seleccionarse desde el header y se guarda
en la sesión; para el resto de usuarios siempre es el laboratorio asignado en
su perfil.
"""

from django.core.exceptions import ValidationError

from core.laboratory.models import Laboratory
from core.utils import is_administrator

SELECTED_LABORATORY_SESSION_KEY = 'selected_laboratory_id'


class ActiveLaboratoryMiddleware:
    """Resuelve ``request.active_laboratory`` antes de ejecutar la vista.

    El laboratorio seleccionado solo se aplica a usuarios Administradores. Si la
    selección de la sesión no existe o el laboratorio está deshabilitado, se
    elimina de la sesión y se usa el laboratorio asignado al usuario.
    """

    def __init__(self, get_response):
        """Guarda la función que procesa la solicitud."""
        self.get_response = get_response

    def __call__(self, request):
        """Calcula el laboratorio activo y continúa con el procesamiento normal."""
        request.active_laboratory = None
        request.is_administrator = False

        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated:
            request.is_administrator = is_administrator(user)
            active_laboratory = None

            if request.is_administrator:
                selected_id = request.session.get(SELECTED_LABORATORY_SESSION_KEY)
                if selected_id:
                    try:
                        active_laboratory = (
                            Laboratory.objects
                            .select_related('site', 'process')
                            .filter(pk=selected_id, enable_laboratory=True)
                            .first()
                        )
                    except (ValidationError, ValueError, TypeError):
                        active_laboratory = None

                    if active_laboratory is None:
                        request.session.pop(SELECTED_LABORATORY_SESSION_KEY, None)
            else:
                request.session.pop(SELECTED_LABORATORY_SESSION_KEY, None)

            if active_laboratory is None:
                active_laboratory = user.laboratory

            request.active_laboratory = active_laboratory

        return self.get_response(request)
