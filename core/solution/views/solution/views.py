import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import get_template
from django.urls import reverse_lazy, reverse
from django.utils.decorators import method_decorator
from django.db.models import Q
from django.views import View
from django.views.decorators.http import require_http_methods
from django.views.generic import CreateView, ListView, UpdateView, DetailView
from xhtml2pdf import pisa

from core.company.models import Company
from core.laboratory.models import Laboratory
from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from core.solution.forms import *
from core.solution.models import Solution, StandardizationSolution, TransactionSolution
from core.user.models import User
from luka import settings


"""Vistas CRUD para la gestión de soluciones del laboratorio."""
class SolutionCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para la creación de una nueva solución en el laboratorio."""
    model = Solution
    form_class = SolutionForm
    template_name = 'solution/create_solution.html'
    permission_required = 'solution.add_solution'

    def dispatch(self, request, *args, **kwargs):
        """Inicializa el objeto como nulo y maneja la petición."""
        self.object = None
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de creación de solución vía AJAX."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    self.object = form.save()
                    code_solution = form.cleaned_data.get('code_solution')
                    messages.success(request, f'Solución "{code_solution}" creada satisfactoriamente!')
                    # Provide redirect URL to detail view for AJAX to use
                    data['success'] = True
                    data['redirect_url'] = self.get_success_url()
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

    def get_success_url(self):
        """Retorna la URL de detalle de la solución creada."""
        return reverse('solution:detail_solution', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        """Agrega título, acción y URLs al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Preparar Solución'
        context['action'] = 'add'
        context['entity'] = 'Preparar Solución'
        context['div'] = '11'
        context['icon'] = 'fa-solid fa-flask-vial'
        # Fallback cancel/back link to the solutions list
        try:
            context['list_url'] = reverse_lazy('solution:list_solution')
        except Exception:
            context['list_url'] = reverse_lazy('solution:list_solution')
        return context


@login_required
@permission_required('solution.view_solution', raise_exception=True)
@require_http_methods(["GET"])
def get_solution_base_data(request, base_id):
    """Obtiene datos de una solución base de la planta activa."""
    laboratory = getattr(request.user, 'active_laboratory', None)
    if laboratory is None:
        return JsonResponse({'error': 'Solución no encontrada'}, status=404)
    try:
        site = laboratory.site
        # Intentar buscar en SolutionBase
        base = SolutionBase.objects.filter(
            id=base_id, solute_reagent_base__site=site).first()
        if base:
            data = {
                'id': str(base.id),
                'solute_reagent_id': str(base.solute_reagent_base.id),
                'solvent_reagent_id': str(base.solvent_reagent_base.id) if base.solvent_reagent_base else None,
                'concentration': base.concentration_base,
                'concentration_unit': base.concentration_unit_base,
            }
            return JsonResponse(data)
        
        # Si no se encuentra, intentar buscar en SolutionStdBase
        base_std = SolutionStdBase.objects.filter(
            id=base_id, solute_std_base__site=site).first()
        if base_std:
            data = {
                'id': str(base_std.id),
                'solute_reagent_id': str(base_std.solute_std_base.id),
                'solvent_reagent_id': str(base_std.solvent_reagent_base.id) if base_std.solvent_reagent_base else None,
                'concentration': base_std.concentration_std_base,
                'concentration_unit': base_std.concentration_unit_base,
            }
            return JsonResponse(data)

        return JsonResponse({'error': 'Solución Base no encontrada'}, status=404)
    except Exception as e:
        return JsonResponse({'error': 'No fue posible obtener la solución base'}, status=500)


# Listado de Soluciones
class SolutionListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista para listar todas las soluciones registradas."""
    model = Solution
    template_name = 'solution/list_solution.html'
    permission_required = 'solution.view_solution'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición del listado de soluciones."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la solicitud AJAX de búsqueda y retorna datos JSON."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'searchdata':

                filters = Q()

                laboratory_id = request.POST.get('filter_laboratory', '').strip()
                code = request.POST.get('filter_code', '').strip()
                description = request.POST.get('filter_description', '').strip()
                prep_date_start = request.POST.get('filter_prep_date_start', '').strip()
                prep_date_end = request.POST.get('filter_prep_date_end', '').strip()
                expire_date_start = request.POST.get('filter_expire_date_start', '').strip()
                expire_date_end = request.POST.get('filter_expire_date_end', '').strip()
                quantity_min = request.POST.get('filter_quantity_min', '').strip()
                quantity_max = request.POST.get('filter_quantity_max', '').strip()
                prepared_by_id = request.POST.get('filter_prepared_by', '').strip()

                if laboratory_id:
                    filters &= Q(laboratory_id=laboratory_id)
                if code:
                    filters &= Q(code_solution__icontains=code)
                if description:
                    filters &= Q(solute_reagent__reagent__description_reagent__icontains=description)
                if prep_date_start:
                    filters &= Q(preparation_date__gte=prep_date_start)
                if prep_date_end:
                    filters &= Q(preparation_date__lte=prep_date_end)
                if expire_date_start:
                    filters &= Q(expire_date_solution__gte=expire_date_start)
                if expire_date_end:
                    filters &= Q(expire_date_solution__lte=expire_date_end)
                if quantity_min:
                    filters &= Q(quantity_available_sln__gte=quantity_min)
                if quantity_max:
                    filters &= Q(quantity_available_sln__lte=quantity_max)
                if prepared_by_id:
                    filters &= Q(preparated_by_id=prepared_by_id)

                reagents = list(Solution.objects.filter(filters).values(
                    'id',
                    'solute_reagent__reagent__description_reagent',
                    'code_solution',
                    'concentration',
                    'concentration_unit',
                    'preparation_date',
                    'expire_date_solution',
                    'quantity_solution',
                    'preparated_by__first_name',
                    'preparated_by__last_name',
                    'preparated_by__cargo',
                    'preparated_by',
                    'quantity_solvent',
                    'preparation_confirmed',
                    'quantity_available_sln'
                ).filter(laboratory=request.user.active_laboratory).order_by('-code_solution'))

                # Formatear el nombre completo
                for reagent in reagents:
                    first_name = reagent.get('preparated_by__first_name', '') or ''
                    last_name = reagent.get('preparated_by__last_name', '') or ''
                    cargo = reagent.get('preparated_by__cargo', '') or ''
                    reagent['preparated_by__get_full_name'] = f"{first_name} {last_name}, {cargo}".strip()

                return JsonResponse(reagents, safe=False)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega título, URL de creación y entidad al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Soluciones'
        context['create_url'] = reverse_lazy('solution:create_solution')
        context['entity'] = 'Soluciones'
        context['div'] = '12'
        context['icon'] = 'fa-solid fa-flask-vial'
        context['today'] = timezone.localdate()
        context['laboratories'] = Laboratory.objects.filter(enable_laboratory=True)
        context['prepared_users'] = User.objects.filter(solution__isnull=False).distinct()
        return context


# Edición de Soluciones
class SolutionUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para editar una solución existente."""
    model = Solution
    form_class = SolutionUpdateForm
    template_name = 'solution/update_solution.html'
    permission_required = 'solution.change_solution'

    def dispatch(self, request, *args, **kwargs):
        """Obtiene la solución a editar y maneja la petición."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de edición de solución."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    self.object = form.save()
                    code_solution = form.cleaned_data.get('code_solution')
                    messages.success(request, f'Solución "{code_solution}" editada satisfactoriamente!')
                else:
                    messages.error(request, form.errors)
                return redirect(self.get_context_data()['list_url'])
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega título, acción y URLs al contexto de edición."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Editar Solución a Preparar'
        context['entity'] = 'Editar Solución a Preparar'
        context['action'] = 'edit'
        context['div'] = '10'
        context['icon'] = 'fa-solid fa-flask-vial'
        context['list_url'] = reverse_lazy('solution:detail_solution', kwargs={'pk': self.object.pk})
        return context


# Confirmación de Preparación de solución
class SolutionConfirmedUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para confirmar la preparación de una solución."""
    model = Solution
    form_class = SolutionConfirmedForm
    template_name = 'solution/confirmed_solution.html'
    permission_required = 'solution.change_solution'

    def dispatch(self, request, *args, **kwargs):
        """Obtiene la solución a confirmar."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la confirmación de preparación vía AJAX."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, f'Solvente Añadido satisfactoriamente!')
                else:
                    messages.error(request, form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega entidad e información de confirmación al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Preparación de Solución ' + self.object.code_solution
        context['action'] = 'edit'
        context['class'] = 'col-md-6'
        context['info_form'] = 'Confirma Preparación de la Solución?'
        return context


# Desechar Remanente de Solución
class SolutionDiscardRemainingView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para desechar el remanente de una solución (quantity_available_sln = 0)."""
    permission_required = 'solution.change_solution'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición de descarte del remanente."""
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        """Renderiza el modal de confirmación para desechar el remanente."""
        instance = get_object_or_404(Solution, pk=kwargs['pk'])
        context = {
            'entity': 'Desechar Remanente',
            'object': instance,
            'action_url': reverse_lazy('solution:discard_remaining_solution', kwargs={'pk': instance.pk}),
        }
        return render(request, 'solution/discard_remaining_solution.html', context)

    def post(self, request, *args, **kwargs):
        """Procesa el descarte del remanente dejando la cantidad disponible en cero."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'discard':
                instance = Solution.objects.get(pk=kwargs['pk'], laboratory=request.user.active_laboratory)
                instance.quantity_available_sln = 0
                instance.save()
                data['success'] = True
                messages.success(request, f'Remanente de la solución "{instance.code_solution}" desechado satisfactoriamente!')
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)


# Detalle de Soluciones
class SolutionDetailView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DetailView):
    """Vista de detalle de una solución con transacciones y estandarizaciones."""
    model = Solution
    template_name = 'solution/detail_solution.html'
    permission_required = 'solution.view_solution'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición de detalle de la solución."""
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Agrega transacciones, estandarizaciones y URLs al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Preparación de Solución'
        context['entity'] = 'Preparación de Solución'
        context['label_url'] = reverse_lazy('solution:solution_label_pdf', kwargs={'pk': self.object.pk})
        context['std_config'] = Standardization.objects.filter(solution_base_id=self.object.solution_base.id).first()
        context['icon'] = 'fa-solid fa-flask-vial'
        context['list_url'] = reverse_lazy('solution:list_solution')
        context['standardizations'] = StandardizationSolution.objects.select_related('solution_to_standardize').filter(solution_to_standardize_id=self.object.id)
        context['standard_count'] = StandardizationSolution.objects.filter(solution_to_standardize_id=self.object.id).count()
        context['transactions'] = TransactionSolution.objects.select_related('solution_inventory').filter(solution_inventory_id=self.object.id)
        context['update_solution'] = reverse_lazy('solution:update_solution', kwargs={'pk': self.object.pk})
        context['add_standardization'] = reverse_lazy('solution:create_std_solution', kwargs={'pk': self.object.pk})
        return context


# Etiqueta de Identificación de Solución
class SolutionLabelPDFDetailView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para generar la etiqueta PDF de identificación de una solución."""
    permission_required = 'solution.view_solution'

    @staticmethod
    def link_callback(uri, rel):
        """
        Convierte URIs a rutas absolutas del sistema de archivos
        """
        sUrl = settings.STATIC_URL  # Típicamente /static/
        sRoot = settings.STATIC_ROOT  # Típicamente /home/userX/project_static/
        mUrl = settings.MEDIA_URL  # Típicamente /media/
        mRoot = settings.MEDIA_ROOT  # Típicamente /home/userX/project_media/

        # Convertir URIs a rutas absolutas del sistema
        if uri.startswith(mUrl):
            path = os.path.join(mRoot, uri.replace(mUrl, ""))
        elif uri.startswith(sUrl):
            path = os.path.join(sRoot, uri.replace(sUrl, ""))
        else:
            return uri

        # Verificar que el archivo existe
        if not os.path.isfile(path):
            print(f'Advertencia: El archivo no existe en la ruta: {path}')
            return None

        return path

    def get(self, request, *args, **kwargs):
        """Genera y retorna el PDF de la etiqueta de identificación."""
        try:
            template = get_template('solution/label_solution.html')
            sln = Solution.objects.get(
                pk=self.kwargs['pk'], laboratory=request.user.active_laboratory)
            company = Company.objects.first()

            context = {
                'sln': sln,
                'company': company,
                'title': f'Etiqueta Sln: {sln.code_solution}',
                'page_size': '101.6mm 80.8mm',
            }

            # Si existe logo, agregar la ruta ABSOLUTA del sistema
            if company and company.company_logo:
                logo_path = os.path.join(settings.MEDIA_ROOT, str(company.company_logo))
                if os.path.isfile(logo_path):
                    context['company_logo_path'] = logo_path
                else:
                    context['company_logo_url'] = company.company_logo.url

            html = template.render(context)
            response = HttpResponse(content_type='application/pdf')

            pisa_status = pisa.CreatePDF(
                html,
                dest=response,
                link_callback=self.link_callback
            )

            if pisa_status.err:
                raise Exception('Error al generar el PDF')

            return response

        except Solution.DoesNotExist:
            messages.error(request, 'La solución no existe')
        except Exception as error:
            messages.error(request, f'Error al generar el PDF: {error}')
            print(f'Error al generar PDF: {error}')

        return HttpResponseRedirect(reverse_lazy('solution:list_solution'))
