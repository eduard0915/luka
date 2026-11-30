"""Vistas para la gestión de análisis de muestras."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.generic import CreateView, DetailView, DeleteView, ListView

from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, scope_queryset_by_laboratory
from core.product.models import SpecificationProduct
from core.sampling.forms import *
from core.sampling.models import *
from core.analytical_method.models import AnalyticalMethod, AnalyticalMethodCalculateRelation
from core.analytical_method.services import (
    _build_gravimetry_equation, build_gravimetry_data, build_spectrophotometry_data,
)
from core.equipment.models import EquipmentUsageLog
from core.solution.models import Solution, TransactionSolution
from core.reagent.models import InventoryReagent, TransactionReagent
from core.user.models import User
from core.utils import round_sig_figs


class SamplingAnalysisDetailView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DetailView):
    """Vista para el detalle del análisis de una muestra."""
    model = SamplingAnalysis
    template_name = 'analysis_sampling/detail_sampling_analysis.html'
    permission_required = 'sampling.view_samplinganalysis'
    queryset = SamplingAnalysis.objects.select_related('analytical_method')

    def get_context_data(self, **kwargs):
        """Agrega procesamientos, ecuaciones, especificaciones y URLs al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Procesamiento de Análisis de Muestra'
        context['entity'] = self.object
        context['analysis_processing'] = self.object.samplinganalysisprocessing_set.filter(relational_calculation=False).select_related(
            'standard_solution__solute_std__reagent',
            'analyzed_by'
        ).order_by('-analyzed_date')
        context['analysis_processing_relational'] = self.object.samplinganalysisprocessing_set.filter(relational_calculation=True).select_related(
            'standard_solution__solute_std__reagent',
            'analyzed_by'
        ).order_by('-analyzed_date')
        context['analysis_processing_relational_new'] = self.object.samplinganalysisprocessingrelation_set.all().order_by('-date_creation')
        context['analysis_count'] = self.object.samplinganalysisprocessing_set.filter(relational_calculation=False).count()
        context['millimole_reacted'] = self.object.millimolereacted_set.select_related(
            'standard_solution_add__solute_std__reagent',
            'standard_solution_spend__solute_std__reagent',
        ).all().order_by('-date_creation')

        # Datos del método analítico
        method = self.object.analytical_method
        context['solutions'] = method.analyticalmethodsolution_set.all()
        context['std_solutions'] = method.analyticalmethodsolutionstd_set.all()
        context['reagents'] = method.analyticalmethodreagent_set.all()
        context['equipments'] = method.analyticalmethodequipment_set.all()
        context['materials'] = method.analyticalmethodmaterial_set.all()
        context['procedures'] = method.analyticalmethodprocedure_set.all()

        # Soluciones del método con su inventario preparado y los usos registrados en este análisis
        base_ids = [item.solution_id for item in context['solutions']]
        inventories_by_base = {}
        for solution in Solution.objects.filter(
            solution_base_id__in=base_ids,
            expire_date_solution__gte=timezone.localdate(),
        ).select_related('solution_base').order_by('-code_solution'):
            inventories_by_base.setdefault(solution.solution_base_id, []).append(solution)

        transactions_by_solution = {}
        for transaction in TransactionSolution.objects.filter(
            sampling_analysis=self.object,
            solution_inventory__solution_base_id__in=base_ids,
        ).select_related('user_transaction').order_by('-date_creation'):
            transactions_by_solution.setdefault(transaction.solution_inventory_id, []).append(transaction)

        context['solutions_data'] = [
            {
                'item': item,
                'inventories': [
                    {
                        'solution': solution,
                        'transactions': transactions_by_solution.get(solution.id, []),
                    }
                    for solution in inventories_by_base.get(item.solution_id, [])
                ],
            }
            for item in context['solutions']
        ]

        # Reactivos del método con su inventario y los usos registrados en este análisis
        reagent_ids = [item.reagent_id for item in context['reagents']]
        inventories_by_reagent = {}
        for inventory in InventoryReagent.objects.filter(
            reagent_id__in=reagent_ids,
            date_expire__gte=timezone.localdate(),
        ).select_related('reagent').order_by('-date_expire', '-date_creation'):
            inventories_by_reagent.setdefault(inventory.reagent_id, []).append(inventory)

        reagent_transactions_by_inventory = {}
        for transaction in TransactionReagent.objects.filter(
            sampling_analysis=self.object,
            reagent_inventory__reagent_id__in=reagent_ids,
        ).select_related('user_transaction').order_by('-date_creation'):
            reagent_transactions_by_inventory.setdefault(transaction.reagent_inventory_id, []).append(transaction)

        context['reagents_data'] = [
            {
                'item': item,
                'inventories': [
                    {
                        'inventory': inventory,
                        'transactions': reagent_transactions_by_inventory.get(inventory.id, []),
                    }
                    for inventory in inventories_by_reagent.get(item.reagent_id, [])
                ],
            }
            for item in context['reagents']
        ]

        # Equipos del método con los usos registrados en este análisis
        usage_logs_by_equipment = {}
        for log in EquipmentUsageLog.objects.filter(
            sampling_analysis=self.object,
        ).select_related('responsible_user').order_by('-use_date'):
            usage_logs_by_equipment.setdefault(log.equipment_id, []).append(log)

        context['equipments_data'] = [
            {
                'item': item,
                'logs': usage_logs_by_equipment.get(item.equipment_instrumental_id, []),
            }
            for item in context['equipments']
        ]
        # Agrupar relaciones de cálculo por descripción y generar LaTeX
        calculate_relations_all = method.analyticalmethodcalculaterelation_set.select_related(
            'analytical_method_calculate'
        ).all().order_by('date_creation')

        equations_data = {}
        current_desc = None
        for cr in calculate_relations_all:
            if cr.calculate_description_relation:
                current_desc = cr.calculate_description_relation
                if current_desc not in equations_data:
                    equations_data[current_desc] = {'num': [], 'den': [], 'gen': [], 'unit': cr.unit_measure_calculate}

            if not current_desc:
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
            str_num = r" \cdot ".join(data['num']) if data['num'] else "1"
            str_den = r" \cdot ".join(data['den']) if data['den'] else "1"
            str_gen = rf" \cdot {r' \cdot '.join(data['gen'])}" if data['gen'] else ""

            label = rf"\text{{{desc}}}"
            if data['unit']:
                label += rf" \text{{ ({data['unit']})}}"

            final_equations.append(rf"{label} = \frac{{{str_num}}}{{{str_den}}}{str_gen}")

        context['final_equations'] = final_equations

        # Mantener calculate_relations original para compatibilidad con botones de 'Calcular' si es necesario
        unique_relations = []
        descriptions_seen = set()
        for rel in calculate_relations_all:
            if rel.calculate_description_relation and rel.calculate_description_relation not in descriptions_seen:
                unique_relations.append(rel)
                descriptions_seen.add(rel.calculate_description_relation)
        context['calculate_relations'] = unique_relations

        # Ecuación del método (cálculos directos) que gobierna el procesamiento
        method_equation = None
        calcules = method.analyticalmethodcalculate_set.all().order_by('date_creation')

        sample_quantity_calc = calcules.exclude(sample_quantity__isnull=True).exclude(sample_quantity='').first()
        context['sample_quantity'] = sample_quantity_calc.sample_quantity if sample_quantity_calc else None
        absorbance_calc = calcules.exclude(absorbance__isnull=True).exclude(absorbance='').first()
        context['absorbance_label'] = absorbance_calc.absorbance if absorbance_calc else 'Absorbancia'
        context['has_aliquot'] = calcules.filter(aliquot=True).exists()
        context['has_standard_two'] = context['analysis_processing'].filter(
            quantity_standard_two__isnull=False
        ).exists()
        context['volumetric_colspan'] = 6 + int(context['has_aliquot']) + int(context['has_standard_two'])
        context['standard_solution_width'] = 35 - 5 * int(context['has_aliquot']) - 5 * int(context['has_standard_two'])

        if method.type_method == 'Gravimetrico':
            basic_latex, calc_terms = build_gravimetry_data(calcules)
            calc_constants = [term for term in calc_terms if term.term_type == 'constant']
            gravimetry_terms = method.gravimetryterm_set.all()
            if calc_constants:
                term_units = calc_terms
            elif gravimetry_terms.exists():
                term_units = list(gravimetry_terms)
            else:
                term_units = []

            if basic_latex:
                method_equation = basic_latex
            if term_units:
                term_equation = _build_gravimetry_equation(basic_latex or '', term_units)
                if term_equation:
                    method_equation = term_equation
        elif method.type_method == 'Espectrofotometrico':
            basic_latex, spectro_terms = build_spectrophotometry_data(calcules)
            if basic_latex:
                method_equation = basic_latex
            if spectro_terms:
                term_equation = _build_gravimetry_equation(basic_latex, spectro_terms)
                if term_equation:
                    method_equation = term_equation
        else:
            num_terms, den_terms, gen_terms = [], [], []

            # Volúmenes estándar en orden de creación (primero = V_Total, segundo = V_2)
            volume_calcs = [c for c in calcules if c.volumen_std]
            second_volume_pks = {c.pk for c in volume_calcs[1:]} if len(volume_calcs) > 1 else set()

            for c in calcules:
                parts = []
                if c.volumen_std:
                    if c.pk in second_volume_pks:
                        # Volumen Estándar 2: incluido en el término combinado (V_Total - V_2)
                        pass
                    elif second_volume_pks:
                        vol_str = r"\left(V_{\text{Total}} - V_{2}\right)"
                        if c.sln_std_base:
                            vol_str += rf" \times \text{{{c.sln_std_base}}}"
                        parts.append(vol_str)
                    else:
                        if c.subtract_blank:
                            vol_str = rf"\left({c.volumen_std} - \text{{Blanco}}\right)"
                        else:
                            vol_str = str(c.volumen_std)
                        if c.sln_std_base:
                            vol_str += rf" \times \text{{{c.sln_std_base}}}"
                        parts.append(vol_str)
                if c.factor:
                    parts.append(str(c.factor))
                if c.sample_quantity:
                    parts.append(str(c.sample_quantity))
                if c.variable:
                    parts.append(str(c.variable))
                if c.aliquot:
                    parts.append(r"\text{Alícuota}")

                term = r" \cdot ".join(parts)
                if not term:
                    continue

                if c.position == 'Numerador':
                    num_terms.append(term)
                elif c.position == 'Denominador':
                    den_terms.append(term)
                elif c.position == 'General':
                    gen_terms.append(term)

            if num_terms or den_terms or gen_terms:
                str_num = r" \cdot ".join(num_terms) if num_terms else "1"
                str_den = r" \cdot ".join(den_terms) if den_terms else "1"
                str_gen = rf" \cdot {r' \cdot '.join(gen_terms)}" if gen_terms else ""
                method_equation = rf"\frac{{{str_num}}}{{{str_den}}}{str_gen}"

        if method_equation:
            desc_calc = calcules.exclude(calculate_description__isnull=True).exclude(calculate_description='').first()
            unit_calc = calcules.exclude(unit_measure_calculate__isnull=True).exclude(unit_measure_calculate='').first()
            if desc_calc:
                label = rf"\text{{{desc_calc.calculate_description}}}"
                if unit_calc:
                    label += rf" \text{{ ({unit_calc.unit_measure_calculate})}}"
                method_equation = rf"{label} = {method_equation}"

        context['method_equation'] = method_equation

        # Obtener la especificación del producto para este análisis
        sampling_process = self.object.sampling_process
        method = self.object.analytical_method
        specification = None
        sampling_point = None

        if sampling_process.point_sampling:
            sampling_point = sampling_process.point_sampling
        elif sampling_process.group_sampling:
            sampling_point = sampling_process.group_sampling.sampling_point

        if sampling_point:
            # Buscar la especificación en el punto de muestreo que coincida con el método
            specification = sampling_point.specification.select_related('method_test__analytical_method').filter(
                method_test__analytical_method=method
            ).first()

        # Si no se encuentra en el punto de muestreo, intentar por el producto
        if not specification:
            product = None
            if sampling_process.point_sampling:
                product = sampling_process.point_sampling.product
            elif sampling_process.group_sampling:
                product = sampling_process.group_sampling.sampling_point.product

            if product:
                specification = SpecificationProduct.objects.select_related('method_test__analytical_method', 'product').filter(
                    product=product,
                    method_test__analytical_method=method
                ).first()

        context['specification'] = specification

        context['icon'] = 'bi bi-calculator'
        context['back'] = reverse_lazy('sampling:detail_sampling_process', kwargs={'pk': self.object.sampling_process.id})

        # URL para agregar procesamiento
        if self.object.analytical_method.type_method == 'Volumetrico':
            context['create_processing_url'] = reverse_lazy('sampling:sampling_analysis_volumetry', kwargs={'pk': self.object.id})
        if self.object.analytical_method.type_method == 'Volumetrico por Retroceso':
            context['create_processing_url'] = reverse_lazy('sampling:create_millimole_reacted', kwargs={'pk': self.object.id})
        elif self.object.analytical_method.type_method == 'Gravimetrico':
            context['create_processing_url'] = reverse_lazy('sampling:sampling_analysis_gravimetry', kwargs={'pk': self.object.id})
        elif self.object.analytical_method.type_method == 'Espectrofotometrico':
            context['create_processing_url'] = reverse_lazy('sampling:sampling_analysis_spectrophotometry', kwargs={'pk': self.object.id})
        elif self.object.analytical_method.type_method == 'Lectura Directa':
            context['create_processing_url'] = reverse_lazy('sampling:sampling_analysis_direct', kwargs={'pk': self.object.id})
        return context


class SamplingAnalysisProcessingCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para el registro de procesamiento de análisis volumétrico."""
    model = SamplingAnalysisProcessing
    form_class = SamplingAnalysisProcessingForm
    template_name = 'analysis_sampling/create_sampling_analysis_processing.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de registro de procesamiento volumétrico."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, '¡Procesamiento Registrado Satisfactoriamente!')
                else:
                    data['error'] = form.errors
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Agrega el análisis a los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        analysis = scope_queryset_by_laboratory(SamplingAnalysis.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))
        kwargs.update({'analysis': analysis})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega la entidad y acción al contexto."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Registro de Procesamiento de Análisis'
        return context


class SamplingAnalysisProcessingGravimetryCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para el registro de procesamiento de análisis gravimétrico."""
    model = SamplingAnalysisProcessing
    form_class = SamplingAnalysisProcessingGravimetryForm
    template_name = 'analysis_sampling/create_sampling_analysis_processing.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de registro de procesamiento gravimétrico."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, '¡Procesamiento Registrado Satisfactoriamente!')
                else:
                    data['error'] = form.errors
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Agrega el análisis a los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        analysis = scope_queryset_by_laboratory(SamplingAnalysis.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))
        kwargs.update({'analysis': analysis})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega la entidad y acción al contexto."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Registro de Procesamiento de Análisis Gravimétrico'
        return context


class SamplingAnalysisProcessingSpectrophotometryCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para el registro de procesamiento de análisis espectrofotométrico."""
    model = SamplingAnalysisProcessing
    form_class = SamplingAnalysisProcessingSpectrophotometryForm
    template_name = 'analysis_sampling/create_sampling_analysis_processing.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de registro de procesamiento espectrofotométrico."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, '¡Procesamiento Registrado Satisfactoriamente!')
                else:
                    data['error'] = form.errors
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Agrega el análisis a los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        analysis = scope_queryset_by_laboratory(SamplingAnalysis.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))
        kwargs.update({'analysis': analysis})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega la entidad y acción al contexto."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Registro de Procesamiento de Análisis Espectrofotométrico'
        return context


class SamplingAnalysisProcessingDirectCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para el registro de análisis por lectura directa (pH, densidad, viscosidad)."""
    model = SamplingAnalysisProcessing
    form_class = SamplingAnalysisProcessingDirectForm
    template_name = 'modal_one.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de registro de lectura directa."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, '¡Procesamiento Registrado Satisfactoriamente!')
                else:
                    data['error'] = form.errors
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Agrega el análisis a los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        analysis = scope_queryset_by_laboratory(SamplingAnalysis.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))
        kwargs.update({'analysis': analysis})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega la entidad con la descripción del método al contexto."""
        context = super().get_context_data(**kwargs)
        analysis = scope_queryset_by_laboratory(SamplingAnalysis.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))
        context['action'] = 'add'
        context['entity'] = 'Registro de ' + str(analysis.analytical_method.description_analytical_method)
        return context


class SamplingAnalysisProcessingRelationCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para el registro de procesamiento de análisis relacional."""
    model = SamplingAnalysisProcessingRelation
    form_class = SamplingAnalysisProcessingRelationForm
    template_name = 'analysis_sampling/create_sampling_analysis_processing.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de registro de cálculo relacional."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, '¡Procesamiento de Calculo de Variables Realizado Satisfactoriamente!')
                else:
                    data['error'] = form.errors
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Agrega el análisis, muestreo y relación de cálculo a los kwargs del formulario."""
        kwargs = super().get_form_kwargs()

        sampling = scope_queryset_by_laboratory(SamplingProcess.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))

        product = None

        if sampling.point_sampling:
            product = sampling.point_sampling.product
        elif sampling.group_sampling:
            product = sampling.group_sampling.sampling_point.product

        relation = AnalyticalMethodCalculateRelation.objects.select_related(
            'analytical_method_calculate', 'product'
        ).filter(
            product=product,
            calculate_description_relation__isnull=False,
            analytical_method_calculate__isnull=True
        ).exclude(calculate_description_relation__in=[None, '']).first()

        analysis = None
        if relation:
            analysis = SamplingAnalysis.objects.filter(
                sampling_process=sampling,
                analytical_method_relation=relation
            ).first()
            if not analysis:
                analysis = SamplingAnalysis.objects.create(
                    sampling_process=sampling,
                    analytical_method_relation=relation
                )
        else:
            analysis = SamplingAnalysis.objects.select_related('sampling_process').filter(sampling_process=self.kwargs.get('pk')).first()

        kwargs.update({
            'analysis': analysis,
            'sampling': sampling,
            'relation': relation
        })
        return kwargs

    def get_form(self, form_class=None):
        """Precarga los valores de numerador y denominador según las relaciones de cálculo."""
        form = super().get_form(form_class)
        analysis_qs = SamplingAnalysis.objects.select_related('sampling_process').filter(sampling_process=self.kwargs.get('pk'))
        sampling = scope_queryset_by_laboratory(SamplingProcess.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))

        product = None
        if sampling.point_sampling:
            product = sampling.point_sampling.product
        elif sampling.group_sampling:
            product = sampling.group_sampling.sampling_point.product

        # Validar que existe un producto
        if not product:
            return form

        # Obtener relaciones de cálculo como QuerySet
        relation_num_qs = AnalyticalMethodCalculateRelation.objects.select_related('product').filter(
            product=product, position='Numerador')

        relation_den_qs = AnalyticalMethodCalculateRelation.objects.select_related('product').filter(
            product=product, position='Denominador')

        _relation = AnalyticalMethodCalculateRelation.objects.select_related('product').filter(
            product=product).exclude(calculate_description_relation__in=[None, '']).first()

        # Inicializar variables
        numerator = 1.0
        denominator = 1.0
        has_num = False
        has_den = False

        # Procesar numerador
        for relation_num in relation_num_qs:
            if relation_num.analytical_method_calculate:
                # Obtener el análisis correspondiente
                target_analysis = analysis_qs.select_related('analytical_method').filter(
                    analytical_method=relation_num.analytical_method_calculate.analytical_method
                ).first()

                if target_analysis and target_analysis.average_concentration:
                    val_num = float(target_analysis.average_concentration)
                    if relation_num.factor:
                        val_num *= relation_num.factor
                    numerator *= val_num
                    has_num = True
            else:
                numerator *= relation_num.factor
                has_num = True

        # Procesar denominador
        for relation_den in relation_den_qs:
            if relation_den.analytical_method_calculate:
                # Obtener el análisis correspondiente
                target_analysis = analysis_qs.select_related('analytical_method').filter(
                    analytical_method=relation_den.analytical_method_calculate.analytical_method
                ).first()

                if target_analysis and target_analysis.average_concentration:
                    val_den = float(target_analysis.average_concentration)
                    if relation_den.factor:
                        val_den *= relation_den.factor
                    denominator *= val_den
                    has_den = True
            else:
                denominator *= relation_den.factor
                has_den = True


        # Establecer valores por defecto si no se encontraron
        if not has_num:
            numerator = 0.0
        if not has_den:
            denominator = 1.0

        # Asignar valores al formulario
        form.initial['numerator'] = round(numerator, 4)
        form.initial['denominator'] = round(denominator, 4)

        # Calcular el resultado
        sign_figs = _relation.sig_figs if _relation.sig_figs else 4

        if denominator != 0:
            form.initial['calcule'] = round_sig_figs(numerator / denominator, sign_figs)
        else:
            form.initial['calcule'] = 0

        return form

    def get_context_data(self, **kwargs):
        """Agrega la entidad con la descripción del cálculo al contexto."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'

        sampling = scope_queryset_by_laboratory(SamplingProcess.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))

        product = None
        if sampling.point_sampling:
            product = sampling.point_sampling.product
        elif sampling.group_sampling:
            product = sampling.group_sampling.sampling_point.product

        relation = AnalyticalMethodCalculateRelation.objects.select_related('product').filter(
            product=product).exclude(calculate_description_relation__in=[None, '']).first()

        if relation:
            context['entity'] = f'Calcular {relation.calculate_description_relation}'
        else:
            context['entity'] = 'Cálculo Relacional'

        context['detail_button'] = 'Si, Ejecutar'
        context['calculo'] = 'True'
        return context


class SamplingAnalysisProcessingRelationDeleteView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DeleteView):
    """Vista para eliminar un cálculo de variables relacionadas."""
    model = SamplingAnalysisProcessingRelation
    template_name = 'analysis_sampling/delete_analysis.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud de eliminación."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Elimina el cálculo de variables relacionadas."""
        data = {}
        try:
            detail = self.object.analytical_method_calculate_relation.calculate_description_relation
            self.object.delete()
            messages.success(request, f'Cálculo de {detail} eliminado satisfactoriamente!')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega la entidad y mensaje de confirmación al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar de Calculo'
        context['delete'] = 'Está seguro de eliminar calculo de parametro?'
        context['info_delete'] = f'{self.object.analytical_method_calculate_relation.calculate_description_relation}'
        return context


class MillimoleReactedCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para el registro de milimoles que reaccionaron en valoración por retroceso."""
    model = MillimoleReacted
    form_class = MillimoleReactedForm
    template_name = 'analysis_sampling/create_sampling_analysis_processing.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de registro de soluciones estándar."""
        data = {}
        try:
            action = request.POST['action']
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, '¡Soluciones Estándar Registrados Satisfactoriamente!')
                else:
                    data['error'] = form.errors
            else:
                data['error'] = 'No ha ingresado datos en los campos'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Agrega el análisis a los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        analysis = scope_queryset_by_laboratory(SamplingAnalysis.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))
        kwargs.update({'analysis': analysis})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega la entidad y acción al contexto."""
        context = super().get_context_data(**kwargs)
        context['action'] = 'add'
        context['entity'] = 'Registro de Soluciones Estándar Adicionada y Gastada'
        return context


class MillimoleReactedDeleteView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DeleteView):
    """Vista para eliminar un registro de milimoles que reaccionaron."""
    model = MillimoleReacted
    template_name = 'analysis_sampling/delete_analysis.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud de eliminación."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Elimina el registro de milimoles."""
        data = {}
        try:
            self.object.delete()
            messages.success(request, f'Registro de milimoles eliminado satisfactoriamente!')
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega la entidad y mensaje de confirmación al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminar Registro de Milimoles'
        context['delete'] = '¿Está seguro de eliminar este registro de milimoles?'
        context['info_delete'] = f'{self.object.millimole}'
        return context


class SamplingAnalysisListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista para el listado de análisis de muestras."""
    model = SamplingAnalysis
    template_name = 'analysis_sampling/list_analysis.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa solicitudes POST para búsqueda y eliminación de análisis."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'searchdata':
                data = []
                for i in SamplingAnalysis.objects.all().select_related(
                    'sampling_process',
                    'sampling_process__group_sampling',
                    'sampling_process__group_sampling__sampling_point',
                    'sampling_process__point_sampling',
                    'analytical_method'
                ):
                    data.append(i.toJSON())
            elif action == 'delete':
                pk = request.POST.get('id')
                obj = scope_queryset_by_laboratory(SamplingAnalysis.objects.all(), self.request.user.active_laboratory).get(pk=pk)
                obj.delete()
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega el título y entidad del listado al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Listado de Análisis de Muestras'
        context['create_url'] = reverse_lazy('sampling:create_sampling_analysis')
        context['list_url'] = reverse_lazy('sampling:list_sampling_analysis')
        context['entity'] = 'Análisis de Muestras'
        return context


class SamplingAnalysisCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista para asociar un método analítico a una muestra."""
    model = SamplingAnalysis
    form_class = SamplingAnalysisForm
    template_name = 'analysis_sampling/create_analysis.html'
    success_url = reverse_lazy('sampling:list_sampling_analysis')
    permission_required = 'sampling.change_samplingprocess'

    def post(self, request, *args, **kwargs):
        """Procesa el formulario de asociación de método analítico."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'add':
                form = self.get_form()
                if form.is_valid():
                    form.save()
                    messages.success(request, f'Método de Analisis Asociado Satisfactoriamente!')
                    data['success'] = True
                else:
                    for field, errors in form.errors.items():
                        for error in errors:
                            if field == '__all__':
                                messages.error(request, error)
                            else:
                                messages.error(request, f"{field}: {error}")
                    data['success'] = False
                    data['errors'] = form.errors
            else:
                data['error'] = 'No ha ingresado a ninguna opción'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_form_kwargs(self):
        """Agrega el proceso de muestreo a los kwargs del formulario."""
        kwargs = super().get_form_kwargs()
        sampling_process = scope_queryset_by_laboratory(SamplingProcess.objects.all(), self.request.user.active_laboratory).get(pk=self.kwargs.get('pk'))
        kwargs.update({'sampling_process': sampling_process})
        return kwargs

    def get_context_data(self, **kwargs):
        """Agrega la entidad y acción al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Asociar Método de Analísis'
        context['action'] = 'add'
        return context


class SamplingAnalysisDeleteView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DeleteView):
    """Vista para eliminar un análisis de muestra."""
    model = SamplingAnalysis
    template_name = 'analysis_sampling/delete_analysis.html'
    success_url = reverse_lazy('sampling:list_sampling_analysis')
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud de eliminación."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Elimina el análisis de muestra."""
        data = {}
        try:
            self.object.delete()
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data)

    def get_context_data(self, **kwargs):
        """Agrega la entidad y mensaje de confirmación al contexto."""
        context = super().get_context_data(**kwargs)
        context['entity'] = 'Eliminación de Método de Análisis de Muestra'
        context['info_delete'] = f'¿Está seguro de eliminar el método de análisis "{self.object.analytical_method}"?'
        return context


class SamplingAnalysisProcessingListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista para el listado de procesamiento de análisis."""
    model = SamplingAnalysisProcessing
    template_name = 'analysis_sampling/list_processing.html'
    permission_required = 'sampling.change_samplingprocess'

    def dispatch(self, request, *args, **kwargs):
        """Procesa la solicitud con protección CSRF exceptuada."""
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        """Retorna los procesamientos del sitio del laboratorio activo."""
        qs = SamplingAnalysisProcessing.objects.select_related(
            'sample_analysis',
            'sample_analysis__sampling_process',
            'sample_analysis__analytical_method',
            'analyzed_by',
            'analytical_method_calculate',
            'analytical_method_calculate_relation'
        )
        if self.request.user.active_laboratory:
            return qs.filter(
                Q(sample_analysis__sampling_process__group_sampling__sampling_point__product__site=self.request.user.active_laboratory.site) |
                Q(sample_analysis__sampling_process__point_sampling__product__site=self.request.user.active_laboratory.site)
            )
        return qs.none()

    def apply_filters(self, qs, request):
        """Aplica los filtros avanzados de analista, fecha, método, concentración y muestra."""
        analyzed_by = request.POST.get('analyzed_by', '').strip()
        date_start = request.POST.get('date_start', '').strip()
        date_end = request.POST.get('date_end', '').strip()
        analytical_method = request.POST.get('analytical_method', '').strip()
        concentration_min = request.POST.get('concentration_min', '').strip()
        concentration_max = request.POST.get('concentration_max', '').strip()
        sample = request.POST.get('sample', '').strip()

        if analyzed_by:
            qs = qs.filter(analyzed_by_id=analyzed_by)
        if date_start:
            qs = qs.filter(analyzed_date__date__gte=date_start)
        if date_end:
            qs = qs.filter(analyzed_date__date__lte=date_end)
        if analytical_method:
            qs = qs.filter(sample_analysis__analytical_method_id=analytical_method)
        if concentration_min:
            qs = qs.filter(concentration_sample__gte=concentration_min)
        if concentration_max:
            qs = qs.filter(concentration_sample__lte=concentration_max)
        if sample:
            qs = qs.filter(sample_analysis__sampling_process__number_sample__icontains=sample)

        return qs

    def post(self, request, *args, **kwargs):
        """Procesa solicitudes POST para la búsqueda de procesamientos (server-side DataTables)."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'searchdata':
                draw = int(request.POST.get('draw', 1))
                start = int(request.POST.get('start', 0))
                length = int(request.POST.get('length', 10))

                qs = self.get_queryset()
                records_total = qs.count()

                qs = self.apply_filters(qs, request)
                records_filtered = qs.count()

                order_column = request.POST.get('order[0][column]', '1')
                order_dir = request.POST.get('order[0][dir]', 'desc')
                order_map = {
                    '0': 'analyzed_by__first_name',
                    '1': 'analyzed_date',
                    '2': 'sample_analysis__analytical_method__description_analytical_method',
                    '3': 'concentration_sample',
                    '4': 'sample_analysis__sampling_process__number_sample',
                }
                order_field = order_map.get(order_column, 'analyzed_date')
                if order_dir == 'desc':
                    order_field = '-' + order_field

                qs = qs.order_by(order_field)[start:start + length]

                page_data = [i.toJSON() for i in qs]

                return JsonResponse({
                    'draw': draw,
                    'recordsTotal': records_total,
                    'recordsFiltered': records_filtered,
                    'data': page_data
                })
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega el título, entidad y opciones de los filtros al contexto."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Listado de Procesamiento de Análisis'
        context['list_url'] = reverse_lazy('sampling:list_sampling_analysis_processing')
        context['entity'] = 'Procesamiento de Análisis'
        base_qs = self.get_queryset()
        context['analysts'] = User.objects.filter(
            pk__in=base_qs.values_list('analyzed_by', flat=True).distinct()
        ).order_by('first_name', 'last_name')
        context['analytical_methods'] = AnalyticalMethod.objects.filter(
            pk__in=base_qs.exclude(sample_analysis__analytical_method__isnull=True)
            .values_list('sample_analysis__analytical_method', flat=True).distinct()
        ).order_by('description_analytical_method')
        return context

