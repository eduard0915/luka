from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views.generic import CreateView, UpdateView, DeleteView
from django.utils.decorators import method_decorator
from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from core.analytical_method.models import DependentCalculation
from core.analytical_method.forms import DependentCalculationForm
from core.product.models import Product


class BaseDependentCalculationView(ValidatePermissionRequiredMixin):
    """Vista base para las operaciones CRUD de cálculos dependientes."""

    permission_required = 'analytical_method.view_dependentcalculation'
    template_name = 'modal_one.html'

    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'add':
                product = Product.objects.get(pk=self.kwargs.get('pk'), site=self.request.user.active_laboratory.site)
                form = self.get_form_class()(request.POST, product=product)
            elif action == 'edit':
                self.object = self.get_object()
                form = self.get_form()
            elif action == 'delete':
                self.object = self.get_object()
                self.object.delete()
                messages.success(request, 'Operación realizada con éxito!')
                return JsonResponse(data)
            else:
                data['error'] = 'No ha ingresado una acción válida'
                return JsonResponse(data)

            if form.is_valid():
                form.save()
                messages.success(request, 'Operación realizada con éxito!')
            else:
                data['error'] = form.errors
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['class'] = 'col-lg-12'
        return context


class DependentCalculationCreateView(LoginRequiredMixin, BaseDependentCalculationView, CreateView):
    """Vista para agregar un cálculo dependiente a un producto."""
    permission_required = 'analytical_method.add_dependentcalculation'

    model = DependentCalculation
    form_class = DependentCalculationForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Agregar Cálculo Dependiente'
        context['action'] = 'add'
        return context


class DependentCalculationUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseDependentCalculationView, UpdateView):
    """Vista para editar un cálculo dependiente de un producto."""
    permission_required = 'analytical_method.change_dependentcalculation'

    model = DependentCalculation
    form_class = DependentCalculationForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Editar Cálculo Dependiente'
        context['action'] = 'edit'
        return context


class DependentCalculationDeleteView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, BaseDependentCalculationView, DeleteView):
    """Vista para eliminar un cálculo dependiente de un producto."""
    permission_required = 'analytical_method.delete_dependentcalculation'

    model = DependentCalculation
    template_name = 'delete_modal.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar Cálculo Dependiente'
        context['info_delete'] = 'Está seguro de eliminar el Cálculo? esta acción es irreversible'
        context['action'] = 'delete'
        return context
