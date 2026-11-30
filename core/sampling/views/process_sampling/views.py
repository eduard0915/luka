"""Vistas para la gestión de procesos de muestreo."""

import os

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.db.models import Q
from django.template.loader import get_template
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.safestring import mark_safe
from django.views import View
from django.views.generic import CreateView, UpdateView, ListView, DetailView
from xhtml2pdf import pisa

from core.analytical_method.models import AnalyticalMethodCalculateRelation, AnalyticalMethodCalculate
from core.company.models import Company
from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from core.product.models import SamplePoint, SpecificationProduct
from core.sampling.forms import *
from core.sampling.models import SamplingProcess, SamplingAnalysis, SamplingAnalysisProcessing, SamplingAnalysisProcessingRelation
from core.user.models import User
from core.utils import format_form_errors
from luka import settings

SAMPLING_STATUS_CHOICES = [
    ('Programada', 'Programada'),
    ('Confirmada', 'Confirmada'),
    ('En Proceso', 'En Proceso'),
    ('Aprobado', 'Aprobado'),
    ('Rechazado', 'Rechazado'),
    ('Cancelado', 'Cancelado'),
]


class SamplingProcessCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para la creación de procesos de muestreo."""
    model = SamplingProcess
    form_class = SamplingProcessForm
    template_name = 'process_sampling/create_process_sampling.html'
    success_url = reverse_lazy('sampling:list_sampling_process')
    permission_required = 'sampling.add_samplingprocess'
    url_redirect = success_url

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        self.object = None
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de creación de proceso de muestreo."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    data['success'] = True
                    data['redirect_url'] = str(self.success_url)
                    messages.success(request, f'Proceso de Muestreo creado satisfactoriamente!')
                else:
                    error_messages = format_form_errors(form)
                    messages.error(request, f'Por favor corrija los errores: {error_messages}')
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el título y configuración de creación al contexto."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Creación de Muestreo'
        context['title'] = 'Creación de Muestreo'
        context['div'] = '12'
        context['list_url'] = self.success_url
        return context


class SamplingProcessUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para la edición de procesos de muestreo."""
    model = SamplingProcess
    form_class = SamplingProcessForm
    template_name = 'process_sampling/create_process_sampling.html'
    success_url = reverse_lazy('sampling:list_sampling_process')
    permission_required = 'sampling.change_samplingprocess'
    url_redirect = success_url

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de edición de proceso de muestreo."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'edit':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    data['success'] = True
                    data['redirect_url'] = str(self.success_url)
                    messages.success(request, f'Proceso de Muestreo editado satisfactoriamente!')
                else:
                    error_messages = format_form_errors(form)
                    messages.error(request, f'Por favor corrija los errores: {error_messages}')
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega el título y configuración de edición al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Edición de Muestreo'
        context['entity'] = 'Edición de Muestreo'
        context['action'] = 'edit'
        context['div'] = '10'
        context['list_url'] = self.success_url
        return context


class SamplingProcessListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista para el listado de procesos de muestreo."""
    model = SamplingProcess
    template_name = 'process_sampling/list_process_sampling.html'
    permission_required = 'sampling.view_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa solicitudes POST para la búsqueda y filtrado de procesos."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'searchdata':
                # Obtener el estado del filtro si existe
                status_filter = request.POST.get('status_filter', None)
                out_specification = request.POST.get('out_specification', None)

                # Filtros de búsqueda avanzada
                filter_point = request.POST.get('filter_point', '').strip()
                filter_number_sample = request.POST.get('filter_number_sample', '').strip()
                filter_date_start = request.POST.get('filter_date_start', '').strip()
                filter_date_end = request.POST.get('filter_date_end', '').strip()
                filter_batch_number = request.POST.get('filter_batch_number', '').strip()
                filter_created_by = request.POST.get('filter_created_by', '').strip()

                user = get_current_user()
                
                if not user.active_laboratory:
                    return JsonResponse([], safe=False)

                qs = SamplingProcess.objects.select_related(
                    'group_sampling',
                    'point_sampling',
                    'sampling_created_by'
                ).filter(
                    Q(group_sampling__sampling_point__specification__product__site=user.active_laboratory.site) |
                    Q(point_sampling__specification__product__site=user.active_laboratory.site)
                ).distinct()
                
                if status_filter:
                    qs = qs.filter(status_sampling=status_filter)

                if filter_point:
                    qs = qs.filter(
                        Q(group_sampling__sampling_point_id=filter_point) |
                        Q(point_sampling_id=filter_point))
                if filter_number_sample:
                    qs = qs.filter(number_sample__icontains=filter_number_sample)
                if filter_date_start:
                    qs = qs.filter(date_sampling_scheduled__date__gte=filter_date_start)
                if filter_date_end:
                    qs = qs.filter(date_sampling_scheduled__date__lte=filter_date_end)
                if filter_batch_number:
                    qs = qs.filter(batch_number__icontains=filter_batch_number)
                if filter_created_by == 'automatic':
                    qs = qs.filter(sampling_created_by__isnull=True)
                elif filter_created_by:
                    qs = qs.filter(sampling_created_by_id=filter_created_by)

                user_site = request.user.active_laboratory.site

                if out_specification == 'True':
                    qs = qs.filter(samplinganalysis__comply='No Cumple').filter(
                        Q(group_sampling__sampling_point__product__site=user_site) |
                        Q(point_sampling__product__site=user_site))

                data = list(qs.values(
                    'id',
                    'group_sampling',
                    'group_sampling__sampling_point__sample_point_code',
                    'group_sampling__sampling_point__sample_point_name',
                    'group_sampling__sampling_point__product__description_product',
                    'date_sampling_scheduled',
                    'sampling_created_by__first_name',
                    'sampling_created_by__last_name',
                    'sampling_created_by__cargo',
                    'number_sample',
                    'point_sampling',
                    'point_sampling__sample_point_code',
                    'point_sampling__sample_point_name',
                    'point_sampling__product__description_product',
                    'status_sampling',
                    'batch_number'
                ).order_by('-date_sampling'))

                # Formatea de campos
                for item in data:
                    if item['date_sampling_scheduled']:
                        item['date_sampling_scheduled'] = timezone.localtime(item['date_sampling_scheduled']).strftime('%Y-%m-%d %H:%M')
                    first_name = item.get('sampling_created_by__first_name', '') or ''
                    last_name = item.get('sampling_created_by__last_name', '') or ''
                    cargo = item.get('sampling_created_by__cargo', '') or ''
                    if first_name or last_name or cargo:
                        item['sampling_created_by__get_full_name'] = f"{first_name} {last_name}, {cargo}".strip()
                    else:
                        item['sampling_created_by__get_full_name'] = 'Automático'
                    if item['group_sampling']:
                        code_point = item.get('group_sampling__sampling_point__sample_point_code', '') or ''
                        name_point = item.get('group_sampling__sampling_point__sample_point_name', '') or ''
                        prod = item.get('group_sampling__sampling_point__product__description_product', '') or ''
                        item['group_sampling'] = f'{code_point} {name_point} - {prod}'.strip()
                    else:
                        code_point = item.get('point_sampling__sample_point_code', '') or ''
                        name_point = item.get('point_sampling__sample_point_name', '') or ''
                        prod = item.get('point_sampling__product__description_product', '') or ''
                        item['point_sampling'] = f'{code_point} {name_point} - {prod}'.strip()
                return JsonResponse(data, safe=False)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega el título, URL de creación y filtros de búsqueda al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Muestreos'
        context['create_url'] = reverse_lazy('sampling:create_sampling_process')
        context['entity'] = 'Muestreos'
        context['div'] = '12'
        context['icon'] = 'fa-solid fa-vials'
        context['status_filter'] = ''
        context['sampling_status_choices'] = SAMPLING_STATUS_CHOICES

        user = self.request.user
        if user.active_laboratory:
            site = user.active_laboratory.site
            context['sampling_points'] = SamplePoint.objects.select_related('product').filter(
                product__site=site
            ).order_by('sample_point_name')
            created_by_ids = SamplingProcess.objects.filter(
                Q(group_sampling__sampling_point__product__site=site) |
                Q(point_sampling__product__site=site)
            ).exclude(
                sampling_created_by__isnull=True
            ).values_list('sampling_created_by_id', flat=True).distinct()
            context['sampling_users'] = User.objects.filter(
                id__in=created_by_ids
            ).order_by('first_name', 'last_name')
        else:
            context['sampling_points'] = SamplePoint.objects.none()
            context['sampling_users'] = User.objects.none()
        return context


class SamplingProcessScheduledListView(SamplingProcessListView):
    """Vista para el listado de muestreos programados."""

    def get_context_data(self, **kwargs):
        """Agrega el filtro de estado 'Programada' al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Muestreos Programados'
        context['entity'] = 'Muestreos Programados'
        context['status_filter'] = 'Programada'
        return context


class SamplingProcessConfirmedListView(SamplingProcessListView):
    """Vista para el listado de muestreos confirmados."""

    def get_context_data(self, **kwargs):
        """Agrega el filtro de estado 'Confirmada' al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Muestreos Confirmados'
        context['entity'] = 'Muestreos Confirmados'
        context['status_filter'] = 'Confirmada'
        return context


class SamplingProcessInProcessListView(SamplingProcessListView):
    """Vista para el listado de muestras en proceso."""

    def get_context_data(self, **kwargs):
        """Agrega el filtro de estado 'En Proceso' al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Muestras En Proceso'
        context['entity'] = 'Muestras En Proceso'
        context['status_filter'] = 'En Proceso'
        return context


class SamplingProcessOutSpecificationListView(SamplingProcessListView):
    """Vista para el listado de muestras fuera de especificación."""

    def get_context_data(self, **kwargs):
        """Agrega el filtro de fuera de especificación al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Muestras Fuera de Especificación'
        context['entity'] = 'Muestras Fuera de Especificación'
        context['out_specification'] = 'True'
        return context


class SamplingProcessDetailView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DetailView):
    """Vista para el detalle de un proceso de muestreo."""
    model = SamplingProcess
    template_name = 'process_sampling/detail_process_sampling.html'
    permission_required = 'sampling.view_samplingprocess'

    def get_object(self, queryset=None):
        """Obtiene el proceso con las relaciones críticas precargadas."""
        if queryset is None:
            queryset = self.get_queryset()
        return queryset.select_related(
            'group_sampling__sampling_point__product',
            'point_sampling__product'
        ).get(pk=self.kwargs['pk'])

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud de detalle del proceso."""
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Agrega especificaciones, análisis, ecuaciones y cálculos al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Detalle de Proceso de Muestreo'
        context['entity'] = self.object.point_sampling.product if self.object.point_sampling else self.object.group_sampling.sampling_point.product

        # Obtener el punto de muestreo y el producto asociado
        sampling_point = (
            self.object.group_sampling.sampling_point if self.object.group_sampling
            else self.object.point_sampling
        )
        product = sampling_point.product if sampling_point else None

        # Obtener especificaciones
        context['specifications'] = (
            sampling_point.specification.select_related('product', 'method_test__analytical_method').order_by('type_test', 'test_prod')
            if sampling_point else SpecificationProduct.objects.none()
        )

        # Obtener análisis y enriquecer con unidades de medida de SpecificationProduct
        sampling_analysis = SamplingAnalysis.objects.select_related('sampling_process', 'analytical_method').filter(
            sampling_process_id=self.object.id)
        
        # Mapear unidades de SpecificationProduct
        if sampling_point:
            specs = sampling_point.specification.all()
            spec_units = {}
            spec_units_relation = {}
            for spec in specs:
                if spec.method_test:
                    spec_units[spec.method_test.analytical_method_id] = spec.unit_measure
                if spec.method_test_relacional:
                    spec_units_relation[spec.method_test_relacional_id] = spec.unit_measure

            # También intentar obtener unidades de AnalyticalMethodCalculate si no están en SpecificationProduct
            method_ids = [sa.analytical_method_id for sa in sampling_analysis]
            calculates = AnalyticalMethodCalculate.objects.filter(analytical_method_id__in=method_ids)
            calculate_units = {c.analytical_method_id: c.unit_measure_calculate for c in calculates}

            for sa in sampling_analysis:
                unit = (
                    spec_units.get(sa.analytical_method_id)
                    or calculate_units.get(sa.analytical_method_id)
                    or spec_units_relation.get(sa.analytical_method_relation_id)
                )
                if not unit:
                    processing = SamplingAnalysisProcessing.objects.filter(
                        sample_analysis_id=sa.id
                    ).select_related('analytical_method_calculate', 'analytical_method_calculate_relation').first()
                    if processing:
                        unit = (
                            processing.analytical_method_calculate.unit_measure_calculate
                            if processing.analytical_method_calculate
                            else None
                        )
                        if not unit and processing.analytical_method_calculate_relation:
                            unit = processing.analytical_method_calculate_relation.unit_measure_calculate
                sa.unit_measure_prod = unit
                sa.unit_measure = unit
        
        context['sampling_analysis'] = sampling_analysis

        # Obtener los cálculos relacionales y generar la ecuación LaTeX siguiendo la lógica de ProductDetailView
        calcules_relation = AnalyticalMethodCalculateRelation.objects.select_related(
            'product', 'analytical_method_calculate'
        ).filter(product_id=product).order_by('date_creation')

        context['calcules_relation'] = calcules_relation

        # Obtener los cálculos realizados para esta muestra para filtrar las ecuaciones visibles
        processed_relations = SamplingAnalysisProcessingRelation.objects.filter(
            sampling_process_id=self.object.id
        ).values_list('analytical_method_calculate_relation__calculate_description_relation', flat=True)

        equations_data = {}
        current_desc = None
        for cr in calcules_relation:
            if cr.calculate_description_relation:
                current_desc = cr.calculate_description_relation
                if current_desc not in equations_data:
                    # Solo incluir si no ha sido procesado
                    if current_desc not in processed_relations:
                        equations_data[current_desc] = {'num': [], 'den': [], 'gen': [], 'unit': cr.unit_measure_calculate}
                    else:
                        # Si ya está procesado, marcar para saltar sus componentes
                        equations_data[current_desc] = None
            
            if not current_desc or equations_data.get(current_desc) is None:
                continue
                
            parts = []
            if cr.analytical_method_calculate:
                parts.append(rf"\text{{{cr.analytical_method_calculate.calculate_description}}}")
            if cr.volumen_std:
                parts.append(str(cr.volumen_std))
            if cr.factor:
                parts.append(str(cr.factor))
            if cr.sample_quantity:
                parts.append(str(cr.sample_quantity))
            if cr.variable:
                parts.append(str(cr.variable))
            
            term = r" \cdot ".join(parts)
            if term:
                if cr.position == 'Numerador':
                    equations_data[current_desc]['num'].append(term)
                elif cr.position == 'Denominador':
                    equations_data[current_desc]['den'].append(term)
                elif cr.position == 'General':
                    equations_data[current_desc]['gen'].append(term)

        final_equations = []
        for desc, data in equations_data.items():
            if data is None:
                continue
            str_num = r" \cdot ".join(data['num']) if data['num'] else "1"
            str_den = r" \cdot ".join(data['den']) if data['den'] else "1"
            str_gen = rf" \cdot {r' \cdot '.join(data['gen'])}" if data['gen'] else ""
            
            label = rf"\text{{{desc}}}"
            if data['unit']:
                label += rf" \text{{ ({data['unit']})}}"
            
            final_equations.append(rf"{label} = \frac{{{str_num}}}{{{str_den}}}{str_gen}")

        context['final_equations'] = final_equations

        context['result_calcule_relation'] = SamplingAnalysisProcessingRelation.objects.select_related(
            'analytical_method_calculate_relation'
        ).filter(
            sampling_process_id=self.kwargs.get('pk')
        )

        context['icon'] = 'bi bi-file-earmark-ruled'
        context['back'] = reverse_lazy('sampling:list_sampling_process')
        return context


class SamplingProcessImageUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para actualizar la foto de la muestra."""
    model = SamplingProcess
    form_class = SamplingProcessImageForm
    template_name = 'process_sampling/confirmation_sampling.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la actualización de la foto de la muestra."""
        data = {}
        try:
            form = self.get_form()
            if form.is_valid():
                form.save()
                messages.success(request, f'Foto de la muestra actualizada satisfactoriamente!')
            else:
                error_messages = format_form_errors(form)
                messages.error(request, f'Por favor corrija los errores: {error_messages}')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega la entidad y acción al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Actualizar Foto de la Muestra'
        context['action'] = 'edit'
        return context


class SamplingProcessConfirmedUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para la confirmación de recepción de muestra."""
    model = SamplingProcess
    form_class = SamplingProcessConfirmedForm
    template_name = 'process_sampling/confirmation_sampling.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la confirmación de la muestra."""
        data = {}
        try:
            form = self.get_form()
            if form.is_valid():
                form.save()
                messages.success(request, f'Muestra Confirmada satisfactoriamente!')
            else:
                error_messages = format_form_errors(form)
                messages.error(request, f'Por favor corrija los errores: {error_messages}')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega la entidad y mensaje de confirmación al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Confirmación Toma de Muestra'
        context['info_form'] = mark_safe('<span class="text-danger me-2">¿Está seguro de confirmar la toma de la muestra?</span>')
        context['action'] = 'edit'
        return context


class SamplingProcessInProcessUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para cambiar el estado de la muestra a 'En Proceso'."""
    model = SamplingProcess
    form_class = SamplingProcessInProcessForm
    template_name = 'process_sampling/confirmation_sampling.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada y obtiene el objeto."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el cambio de estado de la muestra a 'En Proceso' y redirige al análisis si existe."""
        data = {}
        try:
            form = self.get_form()
            if form.is_valid():
                form.save()
                messages.success(request, f'Inicio de Procesamiento de Muestra realizado satisfactoriamente!')
                analysis_id = self.kwargs.get('analysis_id')
                if analysis_id:
                    data['redirect_url'] = reverse_lazy('sampling:detail_sampling_analysis', kwargs={'pk': analysis_id})
            else:
                error_messages = format_form_errors(form)
                messages.error(request, f'Por favor corrija los errores: {error_messages}')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega la entidad y mensaje de inicio de procesamiento al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Inicio de Procesamiento de Muestra'
        context['info_form'] = mark_safe('<span class="text-danger me-2">¿Está seguro de Iniciar Procesamiento de la Muestra?</span>')
        context['action'] = 'edit'
        return context


class SamplingProcessApprovedUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista para la aprobación del control de calidad de la muestra."""
    model = SamplingProcess
    form_class = SamplingProcessApprovedForm
    template_name = 'process_sampling/confirmation_sampling.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la aprobación del control de calidad."""
        data = {}
        try:
            form = self.get_form()
            if form.is_valid():
                result = form.save()
                if isinstance(result, dict) and result.get('error'):
                    messages.error(request, f'Por favor corrija los errores: {result["error"]}')
                else:
                    messages.success(request, f'Control de Calidad Aprobado satisfactoriamente!')
            else:
                error_messages = format_form_errors(form)
                messages.error(request, f'Por favor corrija los errores: {error_messages}')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega la entidad y mensaje de aprobación al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Aprobación de Control de Calidad Muestra'
        context['info_form'] = mark_safe('<span class="text-danger me-2">¿Está seguro de aprobar el control de calidad de la muestra?</span>')
        context['action'] = 'edit'
        return context


class SamplingProcessQualityCertificatePDFView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista para la generación del Certificado de Calidad de un proceso de muestreo."""

    permission_required = 'sampling.change_samplingprocess'
    allowed_status = ['Aprobado', 'Rechazado']

    @staticmethod
    def link_callback(uri, rel):
        """Convierte URIs HTML a rutas absolutas del sistema para que xhtml2pdf acceda a los recursos."""
        sUrl = settings.STATIC_URL
        sRoot = settings.STATIC_ROOT
        mUrl = settings.MEDIA_URL
        mRoot = settings.MEDIA_ROOT

        if uri.startswith(mUrl):
            path = os.path.join(mRoot, uri.replace(mUrl, ""))
        elif uri.startswith(sUrl):
            path = os.path.join(sRoot, uri.replace(sUrl, ""))
        else:
            return uri

        if not os.path.isfile(path):
            return None
        return path

    def get_object(self):
        """Obtiene el proceso del laboratorio activo con sus relaciones."""
        return SamplingProcess.objects.select_related(
            'group_sampling__sampling_point__product',
            'point_sampling__product'
        ).get(
            Q(group_sampling__sampling_point__product__site=self.request.user.active_laboratory.site) |
            Q(point_sampling__product__site=self.request.user.active_laboratory.site),
            pk=self.kwargs['pk'],
        )

    def get(self, request, *args, **kwargs):
        """Genera y retorna el Certificado de Calidad en PDF."""
        try:
            sampling_process = self.get_object()

            if sampling_process.status_sampling not in self.allowed_status:
                messages.error(request, 'El Certificado de Calidad solo está disponible para muestras aprobadas o rechazadas')
                return HttpResponseRedirect(reverse_lazy('sampling:detail_sampling_process', kwargs={'pk': sampling_process.pk}))

            company = Company.objects.exclude(company_logo__isnull=True).exclude(company_logo='').first() or Company.objects.first()

            sampling_point = (
                sampling_process.group_sampling.sampling_point if sampling_process.group_sampling
                else sampling_process.point_sampling
            )

            specifications = (
                sampling_point.specification.select_related('product', 'method_test__analytical_method').order_by('type_test', 'test_prod')
                if sampling_point else SpecificationProduct.objects.none()
            )

            sampling_analysis = SamplingAnalysis.objects.select_related(
                'sampling_process', 'analytical_method'
            ).filter(sampling_process_id=sampling_process.id)

            result_calcule_relation = SamplingAnalysisProcessingRelation.objects.select_related(
                'analytical_method_calculate_relation'
            ).filter(sampling_process_id=sampling_process.id)

            # Mapear unidades y especificaciones de SpecificationProduct
            if sampling_point:
                specs = sampling_point.specification.all()
                spec_units = {
                    (spec.method_test or spec.method_test_relacional).analytical_method_id: spec.unit_measure
                    for spec in specs
                    if spec.method_test or spec.method_test_relacional
                }

                spec_by_method = {
                    spec.method_test.analytical_method_id: spec
                    for spec in specs if spec.method_test
                }
                spec_by_relation = {
                    spec.method_test_relacional_id: spec
                    for spec in specs if spec.method_test_relacional
                }

                method_ids = [sa.analytical_method_id for sa in sampling_analysis]
                calculates = AnalyticalMethodCalculate.objects.filter(analytical_method_id__in=method_ids)
                calculate_units = {c.analytical_method_id: c.unit_measure_calculate for c in calculates}

                for sa in sampling_analysis:
                    sa.unit_measure_prod = spec_units.get(sa.analytical_method_id) or calculate_units.get(sa.analytical_method_id)
                    sa.unit_measure = sa.unit_measure_prod
                    sa.spec_prod = (
                        spec_by_method.get(sa.analytical_method_id)
                        or spec_by_relation.get(sa.analytical_method_relation_id)
                    )

                for cr in result_calcule_relation:
                    cr.spec_prod = spec_by_relation.get(cr.analytical_method_calculate_relation_id)

            template = get_template('process_sampling/pdf_quality_certificate.html')
            context = {
                'object': sampling_process,
                'company': company,
                'sampling_point': sampling_point,
                'specifications': specifications,
                'sampling_analysis': sampling_analysis,
                'result_calcule_relation': result_calcule_relation,
                'title': f'Certificado de Calidad: {sampling_process.number_sample}',
                'today': timezone.now(),
            }

            if company and company.company_logo:
                logo_path = os.path.join(settings.MEDIA_ROOT, str(company.company_logo))
                if os.path.isfile(logo_path):
                    context['company_logo_path'] = logo_path
                else:
                    context['company_logo_url'] = company.company_logo.url

            html = template.render(context)
            response = HttpResponse(content_type='application/pdf')
            response['Content-Disposition'] = f'inline; filename="certificado_calidad_{sampling_process.number_sample}.pdf"'

            pisa_status = pisa.CreatePDF(
                html,
                dest=response,
                link_callback=self.link_callback
            )

            if pisa_status.err:
                raise Exception('Error al generar el PDF')

            return response

        except SamplingProcess.DoesNotExist:
            messages.error(request, 'El proceso de muestreo no existe')
        except Exception as error:
            messages.error(request, f'Error al generar el PDF: {error}')

        return HttpResponseRedirect(reverse_lazy('sampling:list_sampling_process'))
