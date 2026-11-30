"""Vistas para la gestión de capacitaciones de usuarios."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.views import View
from django.views.generic import CreateView, UpdateView, DeleteView

from core.mixins import ValidatePermissionRequiredMixin
from core.user.forms import TrainingForm, TrainingUpdateForm, TrainingCreateForm
from core.user.models import Training, User
from core.utils import is_administrator, redirect_to_file


def can_manage_other_users(user):
    """Indica si el usuario puede administrar capacitaciones de terceros."""
    return is_administrator(user) or user.has_perm('user.change_user')


def training_queryset_for(user):
    """Limita las capacitaciones al propio usuario salvo rol administrativo."""
    queryset = Training.objects.select_related('user')
    if can_manage_other_users(user):
        return queryset
    return queryset.filter(user=user)


def user_queryset_for(user):
    """Limita los usuarios destino al propio usuario salvo rol administrativo."""
    queryset = User.objects.all()
    if can_manage_other_users(user):
        return queryset
    return queryset.filter(pk=user.pk)


# Registro de capacitación
class TrainingCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para registrar una nueva capacitación asociada a un usuario."""
    model = Training
    form_class = TrainingForm
    template_name = 'training/create_training.html'
    permission_required = 'user.add_training'

    def get_target_user(self):
        """Retorna el usuario destino validando el alcance del solicitante."""
        return get_object_or_404(
            user_queryset_for(self.request.user),
            slug=self.kwargs.get('pk'),
        )

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para registrar una nueva capacitación."""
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
                        messages.success(request, 'Capacitación Registrada Satisfactoriamente!')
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
        """Inyecta el usuario al que se asociará la capacitación en los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        kwargs.update({'user': self.get_target_user()})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de creación de capacitación."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Registro de Capacitación'
        return context


# Registro de actualización de capacitación
class TrainingCreateUpdateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para registrar una actualización de una capacitación existente."""
    model = Training
    form_class = TrainingCreateForm
    template_name = 'training/create_training.html'
    permission_required = 'user.add_training'

    def get_training(self):
        """Retorna la capacitación original validando el alcance del solicitante."""
        return get_object_or_404(
            training_queryset_for(self.request.user),
            pk=self.kwargs.get('pk'),
        )

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para registrar una actualización de capacitación."""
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
                        messages.success(request, 'Capacitación Registrada Satisfactoriamente!')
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
        """Inyecta la capacitación original en los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        kwargs.update({'training': self.get_training()})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de actualización de capacitación."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Registro de Actualización de Capacitación'
        context['info_form'] = str(self.get_training())
        return context


# Edición de capacitación
class TrainingUpdateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para editar una capacitación existente."""
    model = Training
    form_class = TrainingUpdateForm
    template_name = 'training/create_training.html'
    permission_required = 'user.change_training'

    def get_queryset(self):
        """Restringe la edición según el alcance del solicitante."""
        return training_queryset_for(self.request.user)

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para editar una capacitación existente."""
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
                        messages.success(request, 'Capacitación editada satisfactoriamente!')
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
        """Agrega el contexto necesario para la plantilla de edición de capacitación."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Edición de Capacitación'
        context['action'] = 'edit'
        return context


# Descarga de soporte de capacitación
class TrainingDownloadView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para descargar el soporte de una capacitación."""
    permission_required = 'user.view_training'

    def get(self, request):
        """Redirige al soporte de la capacitación alojado en el storage."""
        docid = request.GET.get('id')
        doctype = request.GET.get('type')
        if not docid or not doctype:
            return HttpResponse('La solicitud es incorrecta, faltan parámetros', status=400)
        if doctype != 'support_training':
            return HttpResponse('El documento solicitado no existe para el tipo de archivo', status=404)
        document = get_object_or_404(training_queryset_for(request.user), id=docid)
        return redirect_to_file(document.support_training)


# Eliminación de capacitación
class TrainingDeleteView(LoginRequiredMixin, ValidatePermissionRequiredMixin, DeleteView):
    """Vista para eliminar un registro de capacitación."""
    model = Training
    template_name = 'training/delete_training.html'
    permission_required = 'user.delete_training'

    def get_queryset(self):
        """Restringe la eliminación según el alcance del solicitante."""
        return training_queryset_for(self.request.user)

    def dispatch(self, request, *args, **kwargs):
        """Obtiene el objeto de capacitación antes de procesar la solicitud de eliminación."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la eliminación de la capacitación y retorna una respuesta JSON."""
        data = {}
        try:
            self.object.delete()
            messages.success(request, 'Registro de Capacitación Eliminado Satisfactoriamente!')
            data['success'] = True
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de confirmación de eliminación."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar de Registro'
        context['delete'] = 'Está seguro de eliminar capacitación?'
        context['info_delete'] = f'{self.object.description_training}?'
        return context
