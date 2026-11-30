"""Vistas CRUD para la gestión de soluciones estándar base (plantillas de preparación)."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.generic import CreateView, UpdateView, View, ListView

from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from core.solution.forms import SolutionStdBaseForm
from core.solution.models import SolutionStdBase


# Creación de solución estándar base
class SolutionStdBaseCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para la creación de una nueva solución estándar base."""
    model = SolutionStdBase
    form_class = SolutionStdBaseForm
    template_name = 'solution/create_solution_std_base.html'
    permission_required = 'solution.add_solutionstdbase'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición de creación de solución estándar base."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de creación vía AJAX y retorna la respuesta JSON."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, f'Solución Estándar Base creada satisfactoriamente!')
                    data['success'] = True
                else:
                    error_messages = []
                    for field, errors in form.errors.items():
                        if field == '__all__':
                            error_messages.extend([str(e) for e in errors])
                        else:
                            field_label = form.fields[field].label or field
                            for error in errors:
                                error_messages.append(f"{field_label}: {error}")
                    error_text = '<br>'.join(error_messages)
                    messages.error(request, error_text)
                    data['error'] = error_text
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega título, acción y URLs al contexto del template de creación."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Crear Solución Estándar Base'
        context['action'] = 'add'
        context['entity'] = 'Soluciones Estándares Base'
        context['div'] = '10'
        context['icon'] = 'fa-solid fa-flask-vial'
        context['list_url'] = reverse_lazy('solution:list_solution_std_base')
        return context


class SolutionStdBaseUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para editar una solución estándar base existente."""
    model = SolutionStdBase
    form_class = SolutionStdBaseForm
    template_name = 'solution/create_solution_std_base.html'
    permission_required = 'solution.change_solutionstdbase'

    def dispatch(self, request, *args, **kwargs):
        """Obtiene la solución estándar base a editar y maneja la petición."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de edición vía AJAX."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, f'Solución Estándar Base actualizada satisfactoriamente!')
                    data['success'] = True
                else:
                    error_messages = []
                    for field, errors in form.errors.items():
                        if field == '__all__':
                            error_messages.extend([str(e) for e in errors])
                        else:
                            field_label = form.fields[field].label or field
                            for error in errors:
                                error_messages.append(f"{field_label}: {error}")
                    error_text = '<br>'.join(error_messages)
                    messages.error(request, error_text)
                    data['error'] = error_text
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega título, acción y URLs al contexto del template de edición."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Editar Solución Estándar Base'
        context['action'] = 'edit'
        context['entity'] = 'Soluciones Estándares Base'
        context['div'] = '10'
        context['icon'] = 'fa-solid fa-flask-vial'
        context['list_url'] = reverse_lazy('solution:list_solution_std_base')
        return context


# Habilitar soluciones estándar base
class SolutionStdBaseEnableView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para habilitar una solución estándar base."""
    permission_required = 'solution.change_solutionstdbase'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición de habilitación de solución estándar base."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la habilitación de la solución estándar base vía AJAX."""
        data = {}
        try:
            instance = SolutionStdBase.objects.get(pk=kwargs['pk'], solute_std_base__site=request.user.active_laboratory.site)
            instance.enable_solution_std = True
            instance.save()
            data['success'] = True
            messages.success(request, f'Solución Estándar Base habilitada correctamente')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)


class SolutionStdBaseDisableView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para deshabilitar una solución estándar base."""
    permission_required = 'solution.change_solutionstdbase'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición de deshabilitación de solución estándar base."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la deshabilitación de la solución estándar base vía AJAX."""
        data = {}
        try:
            instance = SolutionStdBase.objects.get(pk=kwargs['pk'], solute_std_base__site=request.user.active_laboratory.site)
            instance.enable_solution_std = False
            instance.save()
            data['success'] = True
            messages.success(request, f'Solución Estándar Base deshabilitada correctamente')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)


# Listado de Soluciones Estándar Base
class SolutionStdBaseListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista para listar todas las soluciones estándar base registradas."""
    model = SolutionStdBase
    template_name = 'solution/list_solution_std_base.html'
    permission_required = 'solution.view_solutionstdbase'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición del listado de soluciones estándar base."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la solicitud AJAX de búsqueda y retorna los datos en JSON."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'searchdata':
                slns = SolutionStdBase.objects.filter(
                    solute_std_base__site=request.user.active_laboratory.site
                ).select_related(
                    'solute_std_base'
                ).prefetch_related(
                    'solution_stb_base_to_standardize'
                ).order_by('-solute_std_base__description_reagent')
                rows = []
                for sln in slns:
                    std_list = sln.solution_stb_base_to_standardize.all()
                    std = std_list[0] if std_list else None
                    sln_data = {
                        'id': sln.id,
                        'solute_std_base__description_reagent': sln.solute_std_base.description_reagent,
                        'concentration_std_base': sln.concentration_std_base,
                        'concentration_unit_base': sln.concentration_unit_base,
                        'enable_solution_std': sln.enable_solution_std,
                        'standardizable': sln.standardizable,
                        'stability_solution': sln.stability_solution,
                        'standardization_id': std.id if std else None,
                        'has_standardization': std is not None,
                    }
                    rows.append(sln_data)
                return JsonResponse(rows, safe=False)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega título, URL de creación y entidad al contexto del template de listado."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Soluciones Estándares'
        context['create_url'] = reverse_lazy('solution:create_solution_std_base')
        context['entity'] = 'Maestro de Soluciones Estándares Base'
        context['div'] = '9'
        context['icon'] = 'fa-solid fa-flask-vial'
        return context
