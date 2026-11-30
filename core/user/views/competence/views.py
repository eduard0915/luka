"""Vistas para la gestión de competencias (certificaciones) de usuarios."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.views import View
from django.views.generic import CreateView, UpdateView, DeleteView

from core.mixins import ValidatePermissionRequiredMixin
from core.user.forms import CompetenceForm, CompetenceUpdateForm
from core.user.models import Competence, User
from core.utils import is_administrator, redirect_to_file


def can_manage_other_users(user):
    """Indica si el usuario puede administrar competencias de terceros."""
    return is_administrator(user) or user.has_perm('user.change_user')


def competence_queryset_for(user):
    """Limita las competencias al propio usuario salvo rol administrativo."""
    queryset = Competence.objects.select_related('user')
    if can_manage_other_users(user):
        return queryset
    return queryset.filter(user=user)


def user_queryset_for(user):
    """Limita los usuarios destino al propio usuario salvo rol administrativo."""
    queryset = User.objects.all()
    if can_manage_other_users(user):
        return queryset
    return queryset.filter(pk=user.pk)


# Registro de competencia
class CompetenceCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para registrar una nueva competencia o certificación de un usuario."""
    model = Competence
    form_class = CompetenceForm
    template_name = 'competence/create_competence.html'
    permission_required = 'user.add_competence'

    def get_target_user(self):
        """Retorna el usuario destino validando el alcance del solicitante."""
        return get_object_or_404(
            user_queryset_for(self.request.user),
            slug=self.kwargs.get('pk'),
        )

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para registrar una nueva competencia."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    result = form.save()
                    if isinstance(result, dict) and result.get('error'):
                        data['error'] = result['error']
                    else:
                        messages.success(request, 'Competencia Registrada Satisfactoriamente!')
                        data['success'] = True
                else:
                    data['error'] = str(form.errors)
                    messages.error(request, form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Inyecta el usuario al que se asociará la competencia en los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        kwargs.update({'user': self.get_target_user()})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de creación de competencia."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Registro de Competencia'
        return context


# Edición de competencia
class CompetenceUpdateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para editar una competencia existente."""
    model = Competence
    form_class = CompetenceUpdateForm
    template_name = 'competence/create_competence.html'
    permission_required = 'user.change_competence'

    def get_queryset(self):
        """Restringe la edición según el alcance del solicitante."""
        return competence_queryset_for(self.request.user)

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para editar una competencia."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    result = form.save()
                    if isinstance(result, dict) and result.get('error'):
                        data['error'] = result['error']
                    else:
                        messages.success(request, 'Competencia editada satisfactoriamente!')
                        data['success'] = True
                else:
                    data['error'] = str(form.errors)
                    messages.error(request, form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de edición de competencia."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Edición de Competencia'
        context['action'] = 'edit'
        return context


# Descarga de soporte de competencia
class CompetenceDownloadView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para descargar el soporte de una competencia."""
    permission_required = 'user.view_competence'

    def get(self, request):
        """Redirige al soporte de la competencia alojado en el storage."""
        docid = request.GET.get('id')
        doctype = request.GET.get('type')
        if not docid or not doctype:
            return HttpResponse('La solicitud es incorrecta, faltan parámetros', status=400)
        if doctype != 'support_competence':
            return HttpResponse('El documento solicitado no existe para el tipo de archivo', status=404)
        document = get_object_or_404(competence_queryset_for(request.user), id=docid)
        return redirect_to_file(document.support_competence)


# Eliminación de competencia
class CompetenceDeleteView(LoginRequiredMixin, ValidatePermissionRequiredMixin, DeleteView):
    """Vista para eliminar una competencia."""
    model = Competence
    template_name = 'competence/delete_competence.html'
    permission_required = 'user.delete_competence'

    def get_queryset(self):
        """Restringe la eliminación según el alcance del solicitante."""
        return competence_queryset_for(self.request.user)

    def dispatch(self, request, *args, **kwargs):
        """Obtiene el objeto de competencia antes de procesar la solicitud."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Elimina la competencia y retorna una respuesta JSON."""
        data = {}
        try:
            self.object.delete()
            data['success'] = True
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de confirmación de eliminación."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar Competencia'
        context['delete'] = 'Está seguro de eliminar la competencia?'
        context['info_delete'] = f'{self.object.description_competence}?'
        return context
