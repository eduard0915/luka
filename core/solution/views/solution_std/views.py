"""Vistas CRUD para la gestión de soluciones estándar, incluyendo creación, listado,
confirmación de preparación, detalle y generación de etiquetas PDF."""

import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import get_template
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.http import require_http_methods
from django.views.generic import CreateView, DetailView, ListView, UpdateView
from xhtml2pdf import pisa

from core.company.models import Company
from core.laboratory.models import Laboratory
from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from core.reagent.models import InventoryReagent
from core.solution.forms import SolutionStandardForm, SolutionStdConfirmedForm, SolutionStdUpdateForm
from core.solution.models import SolutionStd, TransactionSolutionStd, StandardizationSolution, Standardization
from core.user.models import User
from luka import settings


# Creación de Soluciones Estándar
class SolutionStandardCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para la creación de una nueva solución estándar."""
    model = SolutionStd
    form_class = SolutionStandardForm
    template_name = 'solution_std/create_solution_std.html'
    permission_required = 'solution.add_solutionstd'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición inicializando el objeto como nulo."""
        self.object = None
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de creación vía AJAX y retorna la respuesta JSON."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    self.object = form.save()
                    messages.success(request, f'Solución Estándar "{self.object.code_solution_std}" creada satisfactoriamente!')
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
                data['error'] = 'No ha ingresado ninguna acción'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_success_url(self):
        """Retorna la URL de detalle de la solución estándar recién creada."""
        return reverse('solution:detail_solution_std', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        """Agrega título, acción y URLs al contexto del template."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Preparar Solución STD'
        context['action'] = 'add'
        context['entity'] = 'Preparar Solución Estándar'
        context['div'] = '11'
        context['icon'] = 'fa-solid fa-flask-vial'
        try:
            context['list_url'] = reverse_lazy('solution:list_solution_std')
        except Exception:
            pass
        return context


# Confirmar Preparación de Sln Estándar
class SolutionStdConfirmedUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para confirmar la preparación de una solución estándar."""
    model = SolutionStd
    form_class = SolutionStdConfirmedForm
    template_name = 'solution/confirmed_solution.html'
    permission_required = 'solution.change_solutionstd'

    def dispatch(self, request, *args, **kwargs):
        """Obtiene la solución estándar a confirmar y maneja la petición."""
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
                    messages.success(request, f'Preparación de Solución Estándar Confirmada satisfactoriamente!')
                else:
                    messages.error(request, form.errors)
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega entidad, acción e información de la solución estándar al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Confirmación de Preparación de Solución STD'
        context['action'] = 'edit'
        context['class'] = 'col-md-6'
        context['info_form'] = 'Confirma Preparación de Solución Estándar ' + self.object.code_solution_std
        return context


# Listado de Soluciones
class SolutionStdListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista para listar todas las soluciones estándar registradas."""
    model = SolutionStd
    template_name = 'solution/list_solution.html'
    permission_required = 'solution.view_solutionstd'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición del listado de soluciones estándar."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la solicitud AJAX de búsqueda y retorna los datos en JSON."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'searchdata':
                from django.db.models import Q
                filters = Q()

                laboratory_id = request.POST.get('filter_laboratory', '').strip()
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
                if description:
                    filters &= Q(solute_std__reagent__description_reagent__icontains=description)
                if prep_date_start:
                    filters &= Q(preparation_std_date__gte=prep_date_start)
                if prep_date_end:
                    filters &= Q(preparation_std_date__lte=prep_date_end)
                if expire_date_start:
                    filters &= Q(expire_std_date_solution__gte=expire_date_start)
                if expire_date_end:
                    filters &= Q(expire_std_date_solution__lte=expire_date_end)
                if quantity_min:
                    filters &= Q(quantity_solution_std__gte=quantity_min)
                if quantity_max:
                    filters &= Q(quantity_solution_std__lte=quantity_max)
                if prepared_by_id:
                    filters &= Q(preparated_std_by_id=prepared_by_id)

                stds = list(SolutionStd.objects.filter(filters).select_related('solute_std__reagent', 'preparated_std_by').values(
                    'id',
                    'solute_std__reagent__description_reagent',
                    'solute_std__reagent__manufacturer',
                    'code_solution_std',
                    'concentration_std',
                    'concentration_unit',
                    'preparation_std_date',
                    'expire_std_date_solution',
                    'quantity_solution_std',
                    'quantity_available_std',
                    'preparated_std_by__first_name',
                    'preparated_std_by__last_name',
                    'preparated_std_by__cargo',
                    'preparated_std_by',
                ).filter(laboratory=request.user.active_laboratory).order_by('-code_solution_std'))

                # Formatear el nombre completo
                for std in stds:
                    first_name = std.get('preparated_std_by__first_name', '') or ''
                    last_name = std.get('preparated_std_by__last_name', '') or ''
                    cargo = std.get('preparated_std_by__cargo', '') or ''
                    std['preparated_std_by__get_full_name'] = f"{first_name} {last_name}, {cargo}".strip()

                return JsonResponse(stds, safe=False)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega título, URL de creación y fecha actual al contexto del listado."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Soluciones Estándar'
        context['create_url'] = reverse_lazy('solution:create_solution_std')
        context['entity'] = 'Soluciones Estándar'
        context['div'] = '12'
        context['icon'] = 'fa-solid fa-flask-vial'
        context['today'] = timezone.now()
        context['laboratories'] = Laboratory.objects.filter(enable_laboratory=True)
        context['prepared_users'] = User.objects.filter(solutionstd__isnull=False).distinct()
        return context


# Edición de Soluciones Estándar
class SolutionStandardUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para editar una solución estándar existente."""
    model = SolutionStd
    form_class = SolutionStdUpdateForm
    template_name = 'solution_std/update_solution_std.html'
    permission_required = 'solution.change_solutionstd'

    def dispatch(self, request, *args, **kwargs):
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    self.object = form.save()
                    messages.success(request, f'Solución Estándar "{self.object.code_solution_std}" editada satisfactoriamente!')
                else:
                    messages.error(request, form.errors)
                return redirect(self.get_context_data()['list_url'])
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Editar Solución Estándar'
        context['entity'] = 'Editar Solución Estándar'
        context['action'] = 'edit'
        context['div'] = '10'
        context['icon'] = 'fa-solid fa-flask-vial'
        context['list_url'] = reverse_lazy('solution:detail_solution_std', kwargs={'pk': self.object.pk})
        return context


# Desechar Remanente de Solución Estándar
class SolutionStdDiscardRemainingView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para desechar el remanente de una solución estándar (quantity_available_std = 0)."""
    permission_required = 'solution.change_solutionstd'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición de descarte del remanente."""
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        """Renderiza el modal de confirmación para desechar el remanente."""
        instance = get_object_or_404(SolutionStd, pk=kwargs['pk'])
        context = {
            'entity': 'Desechar Remanente',
            'object': instance,
            'action_url': reverse_lazy('solution:discard_remaining_std', kwargs={'pk': instance.pk}),
        }
        return render(request, 'solution_std/discard_remaining_solution.html', context)

    def post(self, request, *args, **kwargs):
        """Procesa el descarte del remanente dejando la cantidad disponible en cero."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'discard':
                instance = SolutionStd.objects.get(pk=kwargs['pk'], laboratory=request.user.active_laboratory)
                instance.quantity_available_std = 0
                instance.save()
                data['success'] = True
                messages.success(request, f'Remanente de la solución "{instance.code_solution_std}" desechado satisfactoriamente!')
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)


# Detalle de Solución Estándar
class SolutionStdDetailView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DetailView):
    """Vista de detalle de una solución estándar, mostrando transacciones y configuraciones."""
    model = SolutionStd
    template_name = 'solution_std/detail_solution_std.html'
    permission_required = 'solution.view_solutionstd'

    def dispatch(self, request, *args, **kwargs):
        """Maneja la petición de detalle de la solución estándar."""
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Agrega datos de transacciones y URLs al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Preparación de Solución Estándar'
        context['entity'] = 'Preparación de Solución Estándar'
        context['label_url'] = reverse_lazy('solution:solution_label_std_pdf', kwargs={'pk': self.object.pk})
        context['icon'] = 'fa-solid fa-flask-vial'
        context['list_url'] = reverse_lazy('solution:list_solution_std')
        context['std_config'] = Standardization.objects.filter(solution_stb_base_to_standardize_id=self.object.solution_std_base.id).first()
        context['standardizations'] = StandardizationSolution.objects.select_related('solution_to_standardize').filter(solution_to_standardize_id=self.object.id)
        context['standard_count'] = StandardizationSolution.objects.select_related('solution_to_standardize').filter(solution_to_standardize_id=self.object.id).count()
        context['transactions'] = TransactionSolutionStd.objects.select_related('solution_std_inventory').filter(solution_std_inventory_id=self.object.pk)
        context['add_standardization'] = reverse_lazy('solution:create_std_solution', kwargs={'pk': self.object.pk})
        context['update_solution'] = reverse_lazy('solution:update_solution', kwargs={'pk': self.object.pk})
        context['std'] = reverse_lazy('solution:create_solution_std', kwargs={'pk': self.object.pk})
        return context


@login_required
@permission_required('reagent.view_inventoryreagent', raise_exception=True)
@require_http_methods(["GET"])
def get_inventory_reagent_data(request, reagent_id):
    """Obtiene datos de un reactivo de inventario de la planta activa."""
    laboratory = getattr(request.user, 'active_laboratory', None)
    if laboratory is None:
        return JsonResponse({'error': 'Reactivo no encontrado'}, status=404)
    try:
        inventory_reagent = InventoryReagent.objects.select_related('reagent').get(
            id=reagent_id, reagent__site=laboratory.site)

        data = {
            'id': str(inventory_reagent.id),
            'batch_number': inventory_reagent.batch_number,
            'purity': float(inventory_reagent.purity) if inventory_reagent.purity else None,
            'density': float(inventory_reagent.density) if inventory_reagent.density else None,
            'quantity_stock': float(inventory_reagent.quantity_stock) if inventory_reagent.quantity_stock else None,
            'date_expire': inventory_reagent.date_expire.isoformat() if inventory_reagent.date_expire else None,
            'reagent': {
                'id': str(inventory_reagent.reagent.id),
                'description': inventory_reagent.reagent.description_reagent,
                'code': inventory_reagent.reagent.code_reagent,
                'purity_unit': inventory_reagent.reagent.purity_unit,
                'molecular_weight': float(
                    inventory_reagent.reagent.molecular_weight) if inventory_reagent.reagent.molecular_weight else None,
                'gram_equivalent': float(
                    inventory_reagent.reagent.gram_equivalent) if inventory_reagent.reagent.gram_equivalent else None,
                'ready_to_use': inventory_reagent.reagent.ready_to_use,
                'volumetric': inventory_reagent.reagent.volumetric,  # NUEVO CAMPO
                'stability_solution': inventory_reagent.reagent.stability_solution,
            }
        }
        return JsonResponse(data)
    except InventoryReagent.DoesNotExist:
        return JsonResponse({'error': 'Reactivo no encontrado'}, status=404)
    except Exception as e:
        return JsonResponse({'error': 'No fue posible obtener el reactivo'}, status=500)


# Etiqueta de Identificación de Solución Estándar
class SolutionStdLabelPDFDetailView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para generar la etiqueta PDF de identificación de una solución estándar."""
    permission_required = 'solution.view_solutionstd'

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
        """Genera y retorna el PDF de la etiqueta de identificación de la solución estándar."""
        try:
            template = get_template('solution_std/label_solution_std.html')
            sln = SolutionStd.objects.get(
                pk=self.kwargs['pk'], laboratory=request.user.active_laboratory)
            company = Company.objects.first()

            context = {
                'sln': sln,
                'company': company,
                'title': f'Etiqueta Sln: {sln.code_solution_std}',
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

        except SolutionStd.DoesNotExist:
            messages.error(request, 'La solución Estándar no existe')
        except Exception as error:
            messages.error(request, f'Error al generar el PDF: {error}')
            print(f'Error al generar PDF: {error}')

        return HttpResponseRedirect(reverse_lazy('solution:list_solution_std'))
