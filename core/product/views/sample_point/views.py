"""Vistas para el CRUD de puntos de muestreo asociados a productos.

Incluye la creación, edición, detalle y eliminación de puntos de muestreo.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.generic import CreateView, UpdateView, DetailView, DeleteView

from core.company.models import Site
from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from core.product.forms import SamplePointForm, SamplePointUpdateForm
from core.product.models import SamplePoint, Product
from core.utils import format_form_errors


# Creación de Puntos de Muestreo
class SamplePointCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para la creación de un punto de muestreo asociado a un producto."""

    model = SamplePoint
    form_class = SamplePointForm
    template_name = 'sample_point/create_sample_point.html'
    permission_required = 'product.add_samplepoint'

    def dispatch(self, request, *args, **kwargs):
        """Inicializa el objeto en None y procesa la petición sin CSRF."""
        self.object = None
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la creación del punto de muestreo vía AJAX."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, f'Punto de Muestreo creado satisfactoriamente!')
                else:
                    error_messages = format_form_errors(form)
                    messages.error(request, f'Por favor corrija los errores: {error_messages}')
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Inyecta el producto actual en los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        product = Product.objects.get(pk=self.kwargs.get('pk'), site=self.request.user.active_laboratory.site)
        kwargs.update({'product': product})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega los datos de contexto para la creación del punto de muestreo."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Creación de Punto de Muestreo'
        return context


# Edición de Puntos de Muestreo
class SamplePointUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para la edición de un punto de muestreo existente."""

    model = SamplePoint
    form_class = SamplePointUpdateForm
    template_name = 'sample_point/create_sample_point.html'
    permission_required = 'product.change_samplepoint'

    def dispatch(self, request, *args, **kwargs):
        """Obtiene el objeto actual y procesa la petición sin CSRF."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la edición del punto de muestreo vía AJAX."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, f'Punto de Muestreo editado satisfactoriamente!')
                else:
                    error_messages = format_form_errors(form)
                    messages.error(request, f'Por favor corrija los errores: {error_messages}')
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Inyecta el punto de muestreo actual en los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        sample = SamplePoint.objects.get(pk=self.kwargs.get('pk'), product__site=self.request.user.active_laboratory.site)
        kwargs.update({'sample': sample})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega los datos de contexto para la edición del punto de muestreo."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Edición de Punto de Muestreo'
        context['action'] = 'edit'
        return context


# Detalle de Puntos de Muestreo
class SamplePointDetailView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DetailView):
    """Vista para mostrar el detalle de un punto de muestreo."""

    model = SamplePoint
    template_name = 'sample_point/detail_sample_point.html'
    permission_required = 'product.view_samplepoint'

    def get_context_data(self, **kwargs):
        """Agrega el título de detalle al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Detalle de Punto de Muestreo'
        return context


# Eliminación de Punto de Muestreo
class SamplePointDeleteView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DeleteView):
    """Vista para la eliminación de un punto de muestreo."""

    model = SamplePoint
    template_name = 'delete_modal.html'
    permission_required = 'product.delete_samplepoint'

    def dispatch(self, request, *args, **kwargs):
        """Obtiene el objeto actual y procesa la petición sin CSRF."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Elimina el punto de muestreo y retorna la respuesta JSON."""
        data = {}
        try:
            self.object.delete()
            messages.success(request, 'Punto de Muestreo eliminado satisfactoriamente')
            data['success'] = True
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega los datos de confirmación al contexto del modal de eliminación."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar Punto de Muestreo de Producto'
        context['delete'] = '¿Está seguro de eliminar este punto de muestreo?, esta acción es irreversible.'
        context['info_delete'] = f'Se eliminará el punto de muestreo: {self.object.sample_point_name}'
        return context
