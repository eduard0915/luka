"""Módulo: Vistas CRUD para la gestión de recursos asociados a métodos analíticos (soluciones, reactivos, equipos, materiales, procedimientos)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.generic import CreateView, UpdateView, DeleteView, DetailView

from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from core.analytical_method.models import *
from core.analytical_method.forms import *

class BaseAnalyticalMethodDetailView(ValidatePermissionRequiredMixin):
    """)Vista base para gestionar los recursos asociados a un método analítico."""
    permission_required = 'analytical_method.view_analyticalmethod'
    template_name = 'modal_three.html'
    # template_name = 'modal_one.html'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición HTTP y aplica decoradores CSRF."""
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        """Obtiene el parámetro de acción de la petición GET."""
        self.action = request.GET.get('action')
        return super().get(request, *args, **kwargs)

    def get_form_kwargs(self):
        """Inyecta argumentos adicionales al formulario según el contexto."""
        kwargs = super().get_form_kwargs()
        if isinstance(self, CreateView):
            kwargs['analytical_method'] = AnalyticalMethod.objects.get(pk=self.kwargs.get('pk'), laboratory=self.request.user.active_laboratory)
        else:
            kwargs['analytical_method'] = self.get_object().analytical_method
        return kwargs

    def post(self, request, *args, **kwargs):
        """Procesa el formulario enviado vía AJAX y retorna la respuesta JSON."""
        data = {}
        try:
            if isinstance(self, CreateView):
                form = self.get_form()
            elif isinstance(self, UpdateView):
                self.object = self.get_object()
                form = self.get_form()
            else:
                data['error'] = 'No ha ingresado una acción válida'
                return JsonResponse(data)

            if form.is_valid():
                form.save()
                messages.success(request, f'Operación realizada con éxito!')
            else:
                data['error'] = form.errors
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['class'] = 'col-lg-12'
        return context

# Soluciones
class AnalyticalMethodSolutionCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para asociar una solución a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodSolution
    form_class = AnalyticalMethodSolutionForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Solución'
        context['action'] = 'add'
        return context

class AnalyticalMethodSolutionUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar la solución asociada a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodSolution
    form_class = AnalyticalMethodSolutionForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Solución'
        context['action'] = 'edit'
        return context


# Soluciones Estándar Creación
class AnalyticalMethodSolutionStdCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para asociar una solución estándar a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodSolutionStd
    form_class = AnalyticalMethodSolutionStdForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Solución Estándar'
        context['action'] = 'add'
        return context


# Soluciones Estándar Edición
class AnalyticalMethodSolutionStdUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar la solución estándar asociada."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodSolutionStd
    form_class = AnalyticalMethodSolutionStdForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Solución Estándar'
        context['action'] = 'edit'
        return context

# Reactivos
class AnalyticalMethodReagentCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para asociar un reactivo a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodReagent
    form_class = AnalyticalMethodReagentForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Reactivo'
        context['action'] = 'add'
        return context

class AnalyticalMethodReagentUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar el reactivo asociado."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodReagent
    form_class = AnalyticalMethodReagentForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Reactivo'
        context['action'] = 'edit'
        return context

# Equipos
class AnalyticalMethodEquipmentCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para asociar un equipo instrumental a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodEquipment
    form_class = AnalyticalMethodEquipmentForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Equipo'
        context['action'] = 'add'
        return context

class AnalyticalMethodEquipmentUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar el equipo asociado."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodEquipment
    form_class = AnalyticalMethodEquipmentForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Equipo'
        context['action'] = 'edit'
        return context

# Materiales
class AnalyticalMethodMaterialCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para asociar un material instrumental a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodMaterial
    form_class = AnalyticalMethodMaterialForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Material'
        context['action'] = 'add'
        return context

class AnalyticalMethodMaterialUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar el material asociado."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodMaterial
    form_class = AnalyticalMethodMaterialForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Material'
        context['action'] = 'edit'
        return context

# Crear pasos Procedimiento
class AnalyticalMethodProcedureCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para agregar un paso de procedimiento a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodProcedure
    form_class = AnalyticalMethodProcedureForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Procedimiento'
        context['action'] = 'add'
        return context

# Editar pasos Procedimiento
class AnalyticalMethodProcedureUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar un paso de procedimiento."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodProcedure
    form_class = AnalyticalMethodProcedureForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Procedimiento'
        context['action'] = 'edit'
        return context

class AnalyticalMethodProcedureDetailView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DetailView):
    """)Vista de detalle de un paso de procedimiento."""
    model = AnalyticalMethod
    template_name = 'method/procedure_detail.html'
    permission_required = 'analytical_method.view_analyticalmethod'

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['procedures'] = self.object.analyticalmethodprocedure_set.all().order_by('step_procedure')
        return context

# Eliminación genérica para detalles
class AnalyticalMethodDetailDeleteView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DeleteView):
    """)Vista para eliminar un recurso asociado a un método analítico."""
    permission_required = 'analytical_method.change_analyticalmethod'

    def post(self, request, *args, **kwargs):
        """Procesa la eliminación del registro vía AJAX."""
        data = {}
        try:
            self.get_object().delete()
            messages.success(request, 'Eliminado satisfactoriamente!')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

# Solución Estándar Adicionada en valoración por Retroceso
class SolutionStdBackValuationCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para agregar una solución estándar de retrovaloración."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = SolutionStdBackValuation
    form_class = SolutionStdBackValuationForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Solución Estándar Adicionada en Valoración por Retroceso'
        context['action'] = 'add'
        return context

# Solución Estándar Gastada en valoración por Retroceso
class SolutionStdBackValuationSpentCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para agregar el gasto de solución estándar de retrovaloración."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = SolutionStdBackValuation
    form_class = SolutionStdBackValuationSpentForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Solución Estándar a Gastar en Valoración por Retroceso'
        context['action'] = 'add'
        return context

class SolutionStdBackValuationDeleteView(AnalyticalMethodDetailDeleteView):
    """)Vista para eliminar una solución estándar de retrovaloración."""
    model = SolutionStdBackValuation
    template_name = 'method/delete_method_calcule.html'
    permission_required = 'analytical_method.change_analyticalmethod'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición HTTP y aplica decoradores CSRF."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la eliminación del registro vía AJAX."""
        data = {}
        try:
            self.object.delete()
            messages.success(self.request, 'Variable de Ecuación eliminada satisfactoriamente!')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar Variable de Ecuación'
        context['delete'] = 'Está seguro de eliminar la variable de la ecuación?'
        return context

# Componentes de Corridas (Metales Pesados)
class HeavyMetalCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para agregar un componente de corrida a un método analítico espectroscópico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = HeavyMetal
    form_class = HeavyMetalForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Componente de Corrida'
        context['action'] = 'add'
        return context

class HeavyMetalUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar un componente de corrida."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = HeavyMetal
    form_class = HeavyMetalForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Componente de Corrida'
        context['action'] = 'edit'
        return context

class HeavyMetalDeleteView(AnalyticalMethodDetailDeleteView):
    """)Vista para eliminar un componente de corrida."""
    model = HeavyMetal
    template_name = 'method/delete_method_calcule.html'
    permission_required = 'analytical_method.change_analyticalmethod'

# Términos de la Ecuación Gravimétrica
class GravimetryTermCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para agregar un término a la ecuación de un método gravimétrico."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = GravimetryTerm
    form_class = GravimetryTermForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Término de la Ecuación'
        context['action'] = 'add'
        return context

class GravimetryTermUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar un término de la ecuación gravimétrica."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = GravimetryTerm
    form_class = GravimetryTermForm

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Término de la Ecuación'
        context['action'] = 'edit'
        return context

class GravimetryTermDeleteView(AnalyticalMethodDetailDeleteView):
    """)Vista para eliminar un término de la ecuación gravimétrica."""
    model = GravimetryTerm
    template_name = 'method/delete_method_calcule.html'
    permission_required = 'analytical_method.change_analyticalmethod'

    def post(self, request, *args, **kwargs):
        """Procesa la eliminación del término vía AJAX."""
        data = {}
        try:
            self.get_object().delete()
            messages.success(request, 'Término de ecuación eliminado satisfactoriamente!')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar Término de la Ecuación'
        context['delete'] = 'Está seguro de eliminar el término de la ecuación?'
        return context

# Términos gravimétricos almacenados en AnalyticalMethodCalculate
class GravimetryCalcTermCreateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, CreateView):
    """)Vista para agregar un término (básicos o constante) a la ecuación desde AnalyticalMethodCalculate."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodCalculate
    form_class = GravimetryCalcTermForm
    template_name = 'method/modal_gravimetry_calc_term.html'

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Término de la Ecuación'
        context['action'] = 'add'
        return context

class GravimetryCalcTermUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseAnalyticalMethodDetailView, UpdateView):
    """)Vista para editar un término (básicos o constante) de la ecuación en AnalyticalMethodCalculate."""
    permission_required = 'analytical_method.change_analyticalmethod'
    model = AnalyticalMethodCalculate
    form_class = GravimetryCalcTermForm
    template_name = 'method/modal_gravimetry_calc_term.html'

    def get_context_data(self, **kwargs):
        """Agrega variables de contexto adicionales al template."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Término de la Ecuación'
        context['action'] = 'edit'
        return context
