"""Vistas para la gestión de usuarios, incluyendo creación, edición, detalle y cambio de contraseña."""

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView, DetailView, FormView

from core.laboratory.models import Laboratory
from core.middleware import SELECTED_LABORATORY_SESSION_KEY
from core.mixins import ValidatePermissionRequiredMixin
from core.user.forms import (
    UserForm, UserUpdateAdminForm, UserUpdateForm, UserPasswordUpdateForm,
    UserPasswordChangeForm,
)
from core.user.models import User, Training, Competence
from core.utils import is_administrator


# Selección de laboratorio activo para Administradores
class SelectLaboratoryView(LoginRequiredMixin, View):
    """Guarda en la sesión el laboratorio seleccionado por un Administrador."""

    def post(self, request, *args, **kwargs):
        """Valida el laboratorio, actualiza la sesión y redirige a la página de origen."""
        if not is_administrator(request.user):
            raise PermissionDenied

        laboratory_id = (request.POST.get('laboratory') or '').strip()
        try:
            laboratory = Laboratory.objects.get(pk=laboratory_id, enable_laboratory=True)
        except (Laboratory.DoesNotExist, ValidationError, ValueError, TypeError):
            raise Http404('Laboratorio no encontrado')

        request.session[SELECTED_LABORATORY_SESSION_KEY] = str(laboratory.pk)

        next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
        allowed_hosts = {request.get_host()}
        if not next_url or not url_has_allowed_host_and_scheme(
            next_url, allowed_hosts=allowed_hosts, require_https=request.is_secure()
        ):
            next_url = reverse('start:start')
        return redirect(next_url)


# Creación de usuario
class UserCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para la creación de un nuevo usuario en el sistema."""
    model = User
    form_class = UserForm
    template_name = 'user/create_user.html'
    success_url = reverse_lazy('user:user_list')
    permission_required = 'user.add_user'
    url_redirect = success_url

    def dispatch(self, request, *args, **kwargs):
        """Deshabilita la protección CSRF e inicializa el objeto en None."""
        self.object = None
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para crear un nuevo usuario."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    name_username = form.cleaned_data.get('username')
                    messages.success(request, f'Usuario "{name_username}" creado satisfactoriamente!')
                    data['success'] = True
                else:
                    data['error'] = str(form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de creación de usuario."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Creación de Usuarios'
        context['list_url'] = self.success_url
        context['action'] = 'add'
        context['entity'] = 'Creación de Usuario'
        context['div'] = '10'
        context['icon'] = 'bi bi-person-add'
        return context


# Listado de usuarios
class UserListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista para listar todos los usuarios del sistema."""
    model = User
    template_name = 'user/list_user.html'
    permission_required = 'user.add_user'

    def dispatch(self, request, *args, **kwargs):
        """Deshabilita la protección CSRF para esta vista."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la solicitud AJAX para retornar el listado de usuarios en JSON."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'searchdata':
                users = User.objects.select_related('laboratory__site').values(
                    'id',
                    'date_joined',
                    'last_login',
                    'cedula',
                    'username',
                    'cargo',
                    'groups__name',
                    'email',
                    'is_active',
                    'first_name',
                    'last_name',
                    'slug',
                    'laboratory__laboratory_name',
                    'laboratory__site__site_name',
                ).filter(is_superuser=False).order_by('first_name')
                data = []
                for user in users:
                    user_data = dict(user)
                    lab_name = user_data.pop('laboratory__laboratory_name', '') or ''
                    site_name = user_data.pop('laboratory__site__site_name', '') or ''
                    user_data['laboratory'] = f'{lab_name} - {site_name}' if lab_name and site_name else lab_name or site_name
                    data.append(user_data)
                return JsonResponse(data, safe=False)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de listado de usuarios."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Usuarios'
        context['create_url'] = reverse_lazy('user:user_create')
        context['entity'] = 'Usuarios'
        context['div'] = '12'
        context['icon'] = 'bi bi-people'
        return context


# Edición de usuario por Administrador
class UserUpdateAdminView(LoginRequiredMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para la edición de un usuario por parte del administrador."""
    model = User
    form_class = UserUpdateAdminForm
    template_name = 'user/create_user.html'
    success_url = reverse_lazy('user:user_list')
    permission_required = 'user.change_user'
    url_redirect = success_url

    def dispatch(self, request, *args, **kwargs):
        """Obtiene el objeto de usuario antes de procesar la solicitud de edición."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para actualizar los datos del usuario."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    name_username = form.cleaned_data.get('username')
                    messages.success(request, f'Usuario "{name_username}" actualizado satisfactoriamente!')
                    data['success'] = True
                else:
                    data['error'] = str(form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de edición de usuario."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Edición de Usuarios'
        context['list_url'] = self.success_url
        context['entity'] = 'Edición Usuario'
        context['action'] = 'edit'
        context['div'] = '10'
        context['icon'] = 'bi bi-person-fill-gear'
        return context


# Edición de usuario
class UserUpdateView(LoginRequiredMixin, UpdateView):
    """Vista para que un usuario edite su propia información de perfil."""
    model = User
    form_class = UserUpdateForm
    template_name = 'user/create_user.html'

    def get_queryset(self):
        """Restringe la edición al propio usuario salvo que tenga cambio de usuarios."""
        queryset = User.objects.all()
        user = self.request.user
        if user.has_perm('user.change_user') or is_administrator(user):
            return queryset
        return queryset.filter(pk=user.pk)

    def get_object(self, queryset=None):
        """Verifica explícitamente que el usuario solo edite su propio perfil."""
        obj = super().get_object(queryset=queryset)
        user = self.request.user
        if obj.pk != user.pk and not (user.has_perm('user.change_user') or is_administrator(user)):
            raise PermissionDenied
        return obj

    def dispatch(self, request, *args, **kwargs):
        """Obtiene el objeto de usuario antes de procesar la solicitud de edición."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para actualizar el perfil del usuario."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    name_username = form.cleaned_data.get('username')
                    messages.success(request, f'Usuario "{name_username}" actualizado satisfactoriamente!')
                    data['success'] = True
                else:
                    data['error'] = str(form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de edición de perfil."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Edición de Usuarios'
        context['entity'] = 'Edición Usuario'
        context['action'] = 'edit'
        context['div'] = '11'
        context['icon'] = 'bi bi-person-fill-gear'
        context['list_url'] = reverse_lazy('user:user_detail', kwargs={'slug': self.object.slug})
        return context


# Detalle de Usuario
class UserDetailView(LoginRequiredMixin, ValidatePermissionRequiredMixin, DetailView):
    """Vista para mostrar el detalle del perfil de un usuario incluyendo capacitaciones y competencias."""
    model = User
    template_name = 'user/detail_user.html'
    permission_required = 'user.view_user'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud de detalle de usuario."""
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        """Actualiza el estado de las capacitaciones vencidas antes de retornar el queryset."""
        now = timezone.now()
        Training.objects.filter(
            training_status='Vigente',
            date_training_expire__lte=now
        ).update(training_status='Vencido')
        return super(UserDetailView, self).get_queryset()

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de detalle de usuario."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Perfil de Usuario'
        context['entity'] = 'Perfil de Usuario'
        context['group_user'] = User.objects.values('groups__name').filter(slug=self.kwargs['slug'])
        context['training'] = Training.objects.filter(user__slug=self.kwargs['slug']).order_by('-date_training')
        context['competence'] = Competence.objects.filter(user__slug=self.kwargs['slug']).order_by('-date_competence')
        if self.request.user.has_perm('user.add_user'):
            context['back'] = reverse_lazy('user:user_list')
        context['icon'] = 'bi bi-person-vcard'
        return context


# Cambio de contraseña por usuario
class UserChangePasswordView(LoginRequiredMixin, FormView):
    """Vista para que un usuario cambie su propia contraseña."""
    model = User
    form_class = UserPasswordChangeForm
    template_name = 'user/change_password.html'
    success_url = reverse_lazy('user:change_password')

    def dispatch(self, request, *args, **kwargs):
        """Deshabilita la protección CSRF para esta vista."""
        return super().dispatch(request, *args, **kwargs)

    def get_form(self, form_class=None):
        """Retorna el formulario de cambio de contraseña con las clases de Bootstrap aplicadas."""
        form = UserPasswordChangeForm(user=self.request.user)
        form.fields['old_password'].widget.attrs['class'] = 'form-control'
        form.fields['new_password1'].widget.attrs['class'] = 'form-control'
        form.fields['new_password2'].widget.attrs['class'] = 'form-control'
        return form

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para cambiar la contraseña del usuario."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = UserPasswordChangeForm(user=request.user, data=request.POST)
                if form.is_valid():
                    form.save()
                    update_session_auth_hash(request, form.user)
                    messages.success(request, f'Su contraseña fue actualizada satisfactoriamente!')
                    data['success'] = True
                else:
                    data['error'] = str(form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de cambio de contraseña."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Cambio de Contraseña'
        context['list_url'] = self.success_url
        context['entity'] = 'Cambio de Contraseña'
        context['action'] = 'edit'
        context['div'] = '4'
        context['icon'] = 'bi bi-shield-lock'
        return context

# Reseteo de contraseña por administrador
class UserPasswordUpdateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para que un administrador restablezca la contraseña de un usuario."""
    model = User
    form_class = UserPasswordUpdateForm
    template_name = 'user/change_password.html'
    success_url = reverse_lazy('user:user_list')
    permission_required = 'user.change_user'
    url_redirect = success_url

    def dispatch(self, request, *args, **kwargs):
        """Obtiene el objeto de usuario antes de procesar la solicitud de reseteo de contraseña."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el envío del formulario para resetear la contraseña del usuario."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, f'Contraseña de usuario reseteada satisfactoriamente!')
                    data['success'] = True
                else:
                    data['error'] = str(form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el contexto necesario para la plantilla de reseteo de contraseña."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Reseteo de Contraseña'
        context['list_url'] = self.success_url
        context['entity'] = 'Reseteo de Contraseña de Usuario'
        context['action'] = 'edit'
        context['div'] = '4'
        context['icon'] = 'bi bi-shield-lock'
        return context
