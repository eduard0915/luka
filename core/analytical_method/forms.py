"""Formularios para la aplicación de métodos analíticos.

Define los formularios para la creación y edición de métodos analíticos,
incluyendo soluciones, reactivos, equipos, materiales, procedimientos y cálculos.
"""

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.forms import ModelForm, ModelChoiceField, TextInput, Select, Textarea, CheckboxInput, widgets

from core.analytical_method.models import *
from core.laboratory.models import Laboratory
from core.solution.models import SolutionStdBase, SolutionBase

BOOLEAN = [(True, 'Si'), (False, 'No')]

TYPE_METHOD = [
    ('Volumetrico', 'Volumétrico'),
    ('Volumetrico por Retroceso', 'Volumétrico por Retroceso'),
    ('Volumetrico - Mezcla', 'Volumétrico - Mezcla'),
    ('Volumetrico por Retroceso - Mezcla', 'Volumétrico por Retroceso - Mezcla'),
    ('Gravimetrico', 'Gravimétrico'),
    ('Espectrofotometrico', 'Espectrofotométrico'),
    ('Espectroscopico', 'Espectroscópico'),
    ('Cromatografia de Gases', 'Cromatografía de Gases'),
    ('Lectura Directa', 'Lectura Directa')
]

UNIT_CALCULATE = [
    ('', '----'),
    ('%p/p', '%p/p'),
    ('%p/v', '%p/v'),
    ('%v/v', '%v/v'),
    ('g/mL', 'g/mL'),
    ('mg/L', 'mg/L'),
    ('ppm', 'ppm'),
    ('ppb', 'ppb'),
    ('mg/Kg', 'mg/Kg')
]

POSITION = [('Numerador', 'Numerador'), ('Denominador', 'Denominador')]

STEP = [('', '')] + [(i, i) for i in range(1, 20)]


# Creación de Métodos Analíticos
class AnalyticalMethodForm(ModelForm):
    """Formulario para la creación y edición de métodos analíticos."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando laboratorios habilitados y configurando clases CSS."""
        super().__init__(*args, **kwargs)
        self.fields['laboratory'].queryset = Laboratory.objects.filter(enable_laboratory=True)
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'description_analytical_method': 'col-md-5',
            'code_analytical_method': 'col-md-3',
            'enable_analytical_method': 'col-md-2',
            'sample_size': 'col-md-2',
            'type_method': 'col-md-4',
            'laboratory': 'col-md-4',
            'sig_figs_result': 'col-md-2',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = AnalyticalMethod
        fields = [
            'description_analytical_method',
            'code_analytical_method',
            'enable_analytical_method',
            'sample_size',
            'type_method',
            'laboratory',
            'unit_concentration',
            'sig_figs_result',
        ]
        widgets = {
            'description_analytical_method': TextInput(attrs={
                'class': 'form-control', 'required': True, 'placeholder': 'Nombre del método'}),
            'code_analytical_method': TextInput(attrs={
                'class': 'form-control', 'required': True, 'placeholder': 'Código del método'}),
            'enable_analytical_method': Select(attrs={'class': 'form-control', 'required': True}, choices=BOOLEAN),
            'sample_size': TextInput(attrs={'class': 'form-control', 'required': True, 'step': 'any'}),
            'type_method': Select(attrs={'class': 'form-control', 'required': True}, choices=TYPE_METHOD),
            'laboratory': Select(attrs={'class': 'form-control', 'required': True}),
            'unit_concentration': Select(attrs={'class': 'form-control', 'required': True}, choices=UNIT_CALCULATE),
            'sig_figs_result': TextInput(attrs={'class': 'form-control', 'required': True, 'min': 0}),
        }

    def save(self, commit=True):
        """Guarda el método analítico y retorna los datos o errores."""
        data = {}
        form = super()
        try:
            if form.is_valid():
                data = form.save()
            else:
                data['error'] = form.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodSolutionForm(ModelForm):
    """Formulario para asociar una solución a un método analítico."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando soluciones base habilitadas."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['solution'].queryset = SolutionBase.objects.filter(enable_solution=True)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'solution': 'col-md-8',
            'milliliter_sln': 'col-md-4',
        }
        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = AnalyticalMethodSolution
        fields = ['solution', 'milliliter_sln']
        widgets = {
            'solution': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'milliliter_sln': TextInput(attrs={'class': 'form-control', 'style': 'width: 100%'}),
        }

    def save(self, commit=True):
        """Guarda la relación solución-método analítico."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodSolutionStdForm(ModelForm):
    """Formulario para asociar una solución estándar a un método analítico."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando soluciones estándar base habilitadas."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['solution_std'].queryset = SolutionStdBase.objects.filter(enable_solution_std=True)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodSolutionStd
        fields = ['solution_std']
        widgets = {
            'solution_std': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
        }

    def save(self, commit=True):
        """Guarda la relación solución estándar-método analítico."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodReagentForm(ModelForm):
    """Formulario para asociar un reactivo a un método analítico."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario con los reactivos disponibles."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'reagent': 'col-md-8',
            'amount_reagent': 'col-md-4',
        }
        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = AnalyticalMethodReagent
        fields = ['reagent', 'amount_reagent']
        widgets = {
            'reagent': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'amount_reagent': TextInput(attrs={'class': 'form-control', 'style': 'width: 100%'}),
        }

    def save(self, commit=True):
        """Guarda la relación reactivo-método analítico."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodEquipmentForm(ModelForm):
    """Formulario para asociar un equipo a un método analítico."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario con los equipos disponibles."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodEquipment
        fields = ['equipment_instrumental']
        widgets = {
            'equipment_instrumental': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
        }

    def save(self, commit=True):
        """Guarda la relación equipo-método analítico."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodMaterialForm(ModelForm):
    """Formulario para asociar un material a un método analítico."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario con los materiales disponibles."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodMaterial
        fields = ['material_instrumental']
        widgets = {
            'material_instrumental': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
        }

    def save(self, commit=True):
        """Guarda la relación material-método analítico."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Creación de paso a paso o procedimiento
class AnalyticalMethodProcedureForm(ModelForm):
    """Formulario para agregar un paso de procedimiento a un método analítico."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario con el paso numerado automáticamente."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        if self.analytical_method and not self.instance.pk:
            last_step = AnalyticalMethodProcedure.objects.filter(
                analytical_method=self.analytical_method
            ).order_by('-step_procedure').first()
            if last_step:
                self.fields['step_procedure'].initial = last_step.step_procedure + 1
            else:
                self.fields['step_procedure'].initial = 1
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodProcedure
        fields = ['step_procedure', 'procedure']
        widgets = {
            'procedure': Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Ingrese el procedimiento'}),
            'step_procedure': Select(attrs={'class': 'form-control'}, choices=STEP),
        }

    def save(self, commit=True):
        """Guarda el paso del procedimiento."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Creación de descripción de cálculo
class AnalyticalMethodCalculeDescriptionForm(ModelForm):
    """Formulario para la descripción del cálculo de concentración."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de descripción de cálculo."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['calculate_description', 'unit_measure_calculate']
        widgets = {
            'calculate_description': TextInput(attrs={'class': 'form-control'}),
            'unit_measure_calculate': Select(attrs={'class': 'form-control'}, choices=UNIT_CALCULATE),
        }

    def save(self, commit=True):
        """Guarda la descripción del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Creación Volumen de Estándar
class AnalyticalMethodVolumenStdForm(ModelForm):
    """Formulario para el volumen estándar en el cálculo."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de volumen estándar."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)

        std_ids = AnalyticalMethodSolutionStd.objects.filter(
            analytical_method=self.analytical_method).values_list('solution_std', flat=True)

        self.fields['sln_std_base'].queryset = SolutionStdBase.objects.filter(pk__in=std_ids)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['sln_std_base', 'position', 'subtract_blank']
        widgets = {
            'sln_std_base': Select(attrs={'class': 'form-control'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
            'subtract_blank': Select(attrs={'class': 'form-control'}, choices=BOOLEAN)
        }

    def clean(self):
        """Valida que un método tenga como máximo dos volúmenes estándar."""
        cleaned_data = super().clean()
        if self.instance._state.adding and self.analytical_method:
            existing = AnalyticalMethodCalculate.objects.filter(
                analytical_method=self.analytical_method
            ).exclude(volumen_std__isnull=True).exclude(volumen_std='').count()
            if existing >= 2:
                raise ValidationError(
                    {'sln_std_base': 'Solo se permiten dos Volúmenes Estándar por método.'})
        return cleaned_data

    def save(self, commit=True):
        """Guarda el volumen estándar del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.volumen_std = 'mL Gastados'
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Activar o Desactivar Resta de Blanco
class AnalyticalMethodSubtractBlankForm(ModelForm):
    """Formulario para activar o desactivar la resta de blanco en el cálculo."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de resta de blanco."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['subtract_blank'].label = 'Restar Blanco'
        self.fields['subtract_blank'].help_text = 'Al activarse, la ecuación resta el Blanco al Volumen Estándar.'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['subtract_blank']
        widgets = {
            'subtract_blank': CheckboxInput(attrs={'class': 'form-check-input'})
        }

    def save(self, commit=True):
        """Guarda el estado de la resta de blanco del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Creación Factor Denominador
class AnalyticalMethodFactorForm(ModelForm):
    """Formulario para el factor constante en el cálculo."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de factor constante."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['factor', 'position']
        widgets = {
            'factor': TextInput(attrs={'class': 'form-control'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
        }

    def save(self, commit=True):
        """Guarda el factor constante del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Agregar Cantidad de Muestra
class AnalyticalMethodSampleGramForm(ModelForm):
    """Formulario para la variable de muestra en el cálculo."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de variable de muestra."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['sample_quantity'].required = True
        self.fields['sample_quantity'].initial = 'Gramos de Muestra'
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['sample_quantity', 'position']
        widgets = {
            'sample_quantity': TextInput(attrs={'class': 'form-control', 'required': True}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION)
        }

    def save(self, commit=True):
        """Guarda la variable de muestra del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Agregar Absorbancia (Espectrofotometría)
class AnalyticalMethodAbsorbanceForm(ModelForm):
    """Formulario para la variable de absorbancia en el cálculo espectrofotométrico."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de absorbancia."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['absorbance'].required = True
        self.fields['absorbance'].initial = 'Absorbancia'
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['absorbance', 'position']
        widgets = {
            'absorbance': TextInput(attrs={'class': 'form-control', 'required': True}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION)
        }

    def save(self, commit=True):
        """Guarda la variable de absorbancia del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodAliquotForm(ModelForm):
    """Formulario para la alícuota en el cálculo."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de alícuota."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['position'].required = True
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['position']
        widgets = {
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION)
        }

    def save(self, commit=True):
        """Guarda la alícuota del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.aliquot = True
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Relación de Cálculos
class AnalyticalMethodCalculateRelationForm(ModelForm):
    """Formulario para crear un cálculo relacionado."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de cálculo relacionado."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['analytical_method_calculate'].queryset = AnalyticalMethodCalculate.objects.exclude(
            calculate_description__isnull=True
        ).exclude(calculate_description__exact='')
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculateRelation
        fields = ['analytical_method_calculate', 'position']
        widgets = {
            'analytical_method_calculate': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
        }

    def save(self, commit=True):
        """Guarda el cálculo relacionado."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Relación de Cálculos
class AnalyticalMethodCalculeRelationDescriptionForm(ModelForm):
    """Formulario para la descripción de un cálculo relacionado."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de descripción de cálculo relacionado."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculateRelation
        fields = ['calculate_description_relation', 'unit_measure_calculate']
        widgets = {
            'calculate_description_relation': TextInput(attrs={'class': 'form-control'}),
            'unit_measure_calculate': Select(attrs={'class': 'form-control'}, choices=UNIT_CALCULATE)
        }

    def save(self, commit=True):
        """Guarda la descripción del cálculo relacionado."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodVolumenStdRelationForm(ModelForm):
    """Formulario para el volumen estándar en cálculo relacionado."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de volumen estándar relacionado."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)

        std_ids = AnalyticalMethodSolutionStd.objects.filter(
            analytical_method=self.analytical_method).values_list('solution_std', flat=True)

        self.fields['standard_base'].queryset = SolutionStdBase.objects.filter(pk__in=std_ids)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculateRelation
        fields = ['standard_base', 'position', 'subtract_blank']
        widgets = {
            'standard_base': Select(attrs={'class': 'form-control'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
            'subtract_blank': Select(attrs={'class': 'form-control'}, choices=BOOLEAN)
        }

    def save(self, commit=True):
        """Guarda el volumen estándar del cálculo relacionado."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.volumen_std = 'mL Gastados'
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodFactorRelationForm(ModelForm):
    """Formulario para el factor constante en cálculo relacionado."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de factor relacionado."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculateRelation
        fields = ['factor', 'position']
        widgets = {
            'factor': TextInput(attrs={'class': 'form-control'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
        }

    def save(self, commit=True):
        """Guarda el factor del cálculo relacionado."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class AnalyticalMethodSampleGramRelationForm(ModelForm):
    """Formulario para la variable de muestra en cálculo relacionado."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de muestra relacionada."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['sample_quantity'].required = True
        if not self.instance.sample_quantity:
            self.fields['sample_quantity'].widget.attrs['value'] = 'Gramos de Muestra'
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculateRelation
        fields = ['sample_quantity', 'position']
        widgets = {
            'sample_quantity': TextInput(attrs={'class': 'form-control', 'placeholder': 'Gramos de Muestra'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
        }

    def save(self, commit=True):
        """Guarda la variable de muestra del cálculo relacionado."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Agregar Variable Relacional
class AnalyticalMethodVariableRelationForm(ModelForm):
    """Formulario para la variable adicional en cálculo relacionado."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de variable relacionada."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['variable'].required = True
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculateRelation
        fields = ['variable', 'position']
        widgets = {
            'variable': TextInput(attrs={'class': 'form-control'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
        }

    def save(self, commit=True):
        """Guarda la variable del cálculo relacionado."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Cálculo Relacionado con Operación
class AnalyticalMethodCalculateRelationOperationForm(AnalyticalMethodCalculateRelationForm):
    """Formulario para cálculos relacionados del método con operaciones (+, −, ×, ÷) y agrupaciones.

    Extiende AnalyticalMethodCalculateRelationForm agregando la operación con la que el
    término se combina con el anterior dentro de su grupo, y la referencia al
    término padre para construir sub-expresiones con paréntesis.
    """

    parent = ModelChoiceField(
        queryset=AnalyticalMethodCalculateRelation.objects.none(),
        required=False,
        label='Agrupado Dentro de',
        widget=Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
    )

    @staticmethod
    def _is_group(obj):
        """Indica si el término es un nodo contenedor (grupo) sin contenido propio."""
        return not (obj.analytical_method_calculate or obj.volumen_std or obj.standard_base
                    or obj.factor is not None or obj.variable or obj.sample_quantity)

    @staticmethod
    def _label_parent(obj):
        """Retorna una etiqueta legible del término candidato a ser padre."""
        if obj.analytical_method_calculate:
            label = str(obj.analytical_method_calculate.calculate_description)
        elif obj.volumen_std:
            label = f'Vol. STD: {obj.volumen_std}'
        elif obj.factor is not None:
            label = f'Constante: {obj.factor}'
        elif obj.standard_base:
            label = f'Sol. STD: {obj.standard_base}'
        elif obj.variable:
            label = f'Variable: {obj.variable}'
        elif obj.sample_quantity:
            label = f'Muestra: {obj.sample_quantity}'
        else:
            label = 'Grupo'
        if obj.position:
            label += f' ({obj.position})'
        return label

    def _build_group_consecutive(self, parent_qs):
        """Construye un mapeo pk -> consecutivo para los grupos según orden de creación."""
        groups = [cr.pk for cr in parent_qs.order_by('date_creation') if self._is_group(cr)]
        return {pk: idx + 1 for idx, pk in enumerate(groups)}

    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando los posibles padres del mismo método."""
        super().__init__(*args, **kwargs)

        std_ids = AnalyticalMethodSolutionStd.objects.filter(
            analytical_method=self.analytical_method).values_list('solution_std', flat=True)
        self.fields['standard_base'].queryset = SolutionStdBase.objects.filter(pk__in=std_ids)

        parent_qs = AnalyticalMethodCalculateRelation.objects.filter(
            calculate_description_relation__in=[None, ''])
        if self.analytical_method:
            parent_qs = parent_qs.filter(analytical_method=self.analytical_method)
        if self.instance and self.instance.pk:
            parent_qs = parent_qs.exclude(pk=self.instance.pk)
        field = self.fields['parent']
        field.queryset = parent_qs
        group_consec = self._build_group_consecutive(parent_qs)

        def _label_for(obj):
            if obj.pk in group_consec:
                label = f'Grupo (sub-expresión) -{group_consec[obj.pk]}'
                if obj.position:
                    label += f' ({obj.position})'
                return label
            return self._label_parent(obj)

        field.label_from_instance = _label_for

        col_classes = {
            'analytical_method_calculate': 'col-md-4',
            'subtract_blank': 'col-md-2',
            'factor': 'col-md-2',
            'standard_base': 'col-md-4',
            'operation': 'col-md-4',
            'position': 'col-md-3',
            'parent': 'col-md-3',
            'sample_quantity': 'col-md-2',
        }
        for field_name, form_field in self.fields.items():
            form_field.col_class = col_classes.get(field_name, 'col-md-6')

    class Meta(AnalyticalMethodCalculateRelationForm.Meta):
        """Metadatos del formulario AnalyticalMethodCalculateRelationOperationForm."""
        fields = [
            'analytical_method_calculate', 'standard_base', 'subtract_blank', 'factor', 'operation', 'position',
            'sample_quantity', 'parent'
        ]
        widgets = {
            **AnalyticalMethodCalculateRelationForm.Meta.widgets,
            'subtract_blank': Select(attrs={'class': 'form-control'}, choices=BOOLEAN),
            'factor': TextInput(attrs={'class': 'form-control'}),
            'sample_quantity': TextInput(attrs={'class': 'form-control'}),
            'standard_base': Select(attrs={'class': 'form-control'}),
            'operation': Select(attrs={'class': 'form-control'}, choices=[('', 'Multiplicar (×)')] + OPERATION[1:]),
        }

    def clean_operation(self):
        """Normaliza la operación vacía a None (equivale a multiplicar)."""
        return self.cleaned_data.get('operation') or None

    def clean(self):
        """Valida que el término no se agrupe dentro de sí mismo ni de sus descendientes."""
        cleaned_data = super().clean()
        parent = cleaned_data.get('parent')
        if parent and self.instance and self.instance.pk:
            ancestor = parent
            while ancestor is not None:
                if ancestor.pk == self.instance.pk:
                    raise ValidationError({
                        'parent': 'Un término no puede agruparse dentro de sí mismo ni de sus descendientes.'
                    })
                ancestor = ancestor.parent
        return cleaned_data


# Agregar Variable a calculo
class AnalyticalMethodVariableForm(ModelForm):
    """Formulario para la variable adicional en el cálculo."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de variable adicional."""
        self.analytical_method = kwargs.pop('analytical_method', None)

        GRAVIMETRY = [('Peso Bruto', 'Peso Bruto'), ('Peso Filtro', 'Peso Filtro')]

        instance = kwargs.get('instance')
        if instance and not getattr(instance, 'variable', None):
            if self.analytical_method and self.analytical_method.type_method == 'Gravimetrico':
                instance.variable = 'Peso Bruto'

        super().__init__(*args, **kwargs)
        self.fields['variable'].required = True
        if self.analytical_method.type_method == 'Gravimetrico':
            self.fields['variable'].widget = Select(attrs={'class': 'form-control', 'required': True})
            self.fields['variable'].widget.choices = GRAVIMETRY
            if not instance:
                self.fields['variable'].initial = 'Peso Bruto'
        else:
            self.fields['variable'].widget = TextInput(attrs={'class': 'form-control', 'required': True})
            if not getattr(instance, 'variable', None):
                self.fields['variable'].widget.attrs['value'] = 'Gramos de Muestra'
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['variable', 'position']
        widgets = {
            'variable': Select(attrs={'class': 'form-control', 'required': True}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION)
        }

    def save(self, commit=True):
        """Guarda la variable adicional del cálculo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class SolutionStdBackValuationForm(ModelForm):
    """Formulario para la solución estándar de retrovaloración."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de retrovaloración."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = SolutionStdBackValuation
        fields = ['solution_std', 'volume_std_back']
        widgets = {
            'solution_std': Select(attrs={'class': 'form-control', 'required': True}),
            'volume_std_back': TextInput(attrs={'class': 'form-control', 'required': True})
        }

    def save(self, commit=True):
        """Guarda la configuración de retrovaloración."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class SolutionStdBackValuationSpentForm(ModelForm):
    """Formulario para el gasto de solución estándar de retrovaloración."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario de gasto de retrovaloración."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = SolutionStdBackValuation
        fields = ['solution_std']
        widgets = {
            'solution_std': Select(attrs={'class': 'form-control', 'required': True})
        }

    def save(self, commit=True):
        """Guarda el gasto de retrovaloración."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                self.volume_std_back = 0
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class HeavyMetalForm(ModelForm):
    """Formulario para la creación y edición de componentes de corridas (metales pesados)."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario asignando el método analítico de la instancia actual."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = HeavyMetal
        fields = ['metal_description', 'unit_measure', 'detection_limit', 'quantification_limit']
        widgets = {
            'metal_description': TextInput(attrs={'class': 'form-control', 'required': True, 'placeholder': 'Descripción del metal'}),
            'unit_measure': Select(attrs={'class': 'form-control', 'required': True}, choices=UNIT_CALCULATE),
            'detection_limit': TextInput(attrs={'class': 'form-control', 'step': 'any'}),
            'quantification_limit': TextInput(attrs={'class': 'form-control', 'step': 'any'}),
        }

    def save(self, commit=True):
        """Guarda el componente de corrida asignando el método analítico."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class DependentCalculationForm(ModelForm):
    """Formulario para crear/editar un cálculo dependiente con consecutivo autoasignado."""

    def __init__(self, *args, **kwargs):
        self.product = kwargs.pop('product', None)
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = DependentCalculation
        fields = ['calcule_description']
        widgets = {
            'calcule_description': TextInput(attrs={'class': 'form-control', 'required': True}),
        }

    def save(self, commit=True):
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.product:
                    instance.product = self.product
                    last = DependentCalculation.objects.filter(product=self.product).order_by('consecutive').last()
                    instance.consecutive = last.consecutive + 1 if last else 1
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Términos de la Ecuación Gravimétrica
class GravimetryTermForm(ModelForm):
    """Formulario para crear y editar los términos de la ecuación gravimétrica.

    El término puede ser un valor constante o el cálculo básico de gravimetría;
    cada término define la operación con la que se combina con el anterior.
    """
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario validando la existencia de un cálculo básico previo."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)

        basic_qs = GravimetryTerm.objects.filter(term_type='basic')
        if self.analytical_method:
            basic_qs = basic_qs.filter(analytical_method=self.analytical_method)
        else:
            basic_qs = basic_qs.none()
        if self.instance and self.instance.pk:
            basic_qs = basic_qs.exclude(pk=self.instance.pk)
        self._basic_exists = basic_qs.exists()

        self.fields['constant_value'].label = 'Valor Constante'
        self.fields['term_type'].label = 'Tipo de Término'
        self.fields['operation'].label = 'Operación con el Término Anterior'
        self.fields['consecutive'].label = 'Orden'
        self.fields['consecutive'].required = False
        if not self.instance.pk and self.analytical_method:
            last = GravimetryTerm.objects.filter(
                analytical_method=self.analytical_method).order_by('consecutive').last()
            self.fields['consecutive'].initial = last.consecutive + 1 if last else 1
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = GravimetryTerm
        fields = ['term_type', 'constant_value', 'operation', 'consecutive']
        widgets = {
            'term_type': Select(attrs={'class': 'form-control', 'required': True}, choices=GRAVIMETRY_TERM_TYPE),
            'constant_value': TextInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'Ej: 100'}),
            'operation': Select(attrs={'class': 'form-control'},
                                choices=[('', '----')] + OPERATION),
            'consecutive': TextInput(attrs={'class': 'form-control', 'type': 'number', 'min': 1}),
        }

    def clean(self):
        """Valida el valor de las constantes y la unicidad del cálculo básico."""
        cleaned_data = super().clean()
        term_type = cleaned_data.get('term_type')
        constant_value = cleaned_data.get('constant_value')
        if term_type == 'constant' and constant_value is None:
            raise ValidationError({'constant_value': 'Ingrese el valor de la constante.'})
        if term_type == 'basic' and self._basic_exists:
            raise ValidationError({'term_type': 'Ya existe un término de cálculo básico para este método.'})
        return cleaned_data

    def save(self, commit=True):
        """Guarda el término asignando el método analítico y su orden consecutivo."""
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                if instance.term_type == 'basic':
                    instance.constant_value = None
                if not instance.consecutive:
                    last = GravimetryTerm.objects.filter(
                        analytical_method=instance.analytical_method).order_by('consecutive').last()
                    instance.consecutive = last.consecutive + 1 if last else 1
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Términos gravimétricos guardados en AnalyticalMethodCalculate
GRAVIMETRY_TERM_ORDER = [(i, str(i)) for i in range(1, 6)]


class GravimetryCalcTermForm(ModelForm):
    """Formulario para los términos gravimétricos almacenados en AnalyticalMethodCalculate.

    El término puede ser los Básicos de Gravimetría (se crean/marcan sus filas) o
    una Constante (valor en ``factor``, habilitado solo para ese tipo). El orden
    (posición 1 a 5) y la operación con el término anterior son seleccionables;
    la operación puede ir en blanco cuando no se requiere.
    """

    def __init__(self, *args, **kwargs):
        """Inicializa el formulario y precarga el orden del siguiente término."""
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)
        self.fields['term_type'].label = 'Tipo de Término'
        self.fields['term_type'].required = True
        if self.analytical_method and self.analytical_method.type_method == 'Espectrofotometrico':
            self.fields['term_type'].choices = [
                ('absorbance', 'Absorbancia'), ('constant', 'Constante')]
        else:
            self.fields['term_type'].choices = [
                ('basic', 'Básicos Gravimetría'), ('constant', 'Constante')]
        self.fields['factor'].label = 'Constante'
        self.fields['factor'].required = False
        self.fields['operation'].label = 'Operación con el Término Anterior'
        self.fields['consecutive'].label = 'Orden (posición en la ecuación)'
        self.fields['consecutive'].required = True
        if not self.instance.pk and self.analytical_method:
            last = AnalyticalMethodCalculate.objects.filter(
                analytical_method=self.analytical_method,
                term_type__in=['basic', 'constant', 'absorbance']
            ).order_by('consecutive').last()
            next_order = (last.consecutive + 1) if last and last.consecutive else 1
            self.fields['consecutive'].initial = min(next_order, 5)
        for form in self.visible_fields():
            form.field.widget.attrs['class'] = 'form-control'
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['term_type', 'factor', 'operation', 'consecutive']
        widgets = {
            'term_type': Select(attrs={'class': 'form-control', 'required': True},
                                choices=[('basic', 'Básicos Gravimetría'), ('constant', 'Constante')]),
            'factor': TextInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'Ej: 100'}),
            'operation': Select(attrs={'class': 'form-control'},
                                choices=[('', 'Sin operación')] + OPERATION),
            'consecutive': Select(attrs={'class': 'form-control', 'required': True},
                                  choices=GRAVIMETRY_TERM_ORDER),
        }

    def clean_consecutive(self):
        """Valida que el orden sea una posición entre 1 y 5."""
        value = self.cleaned_data.get('consecutive')
        if value is None or value not in dict(GRAVIMETRY_TERM_ORDER):
            raise ValidationError('Seleccione la posición del término (1 a 5).')
        return value

    def clean(self):
        """Valida la constante y que la absorbancia del método esté registrada."""
        cleaned_data = super().clean()
        term_type = cleaned_data.get('term_type')
        factor = cleaned_data.get('factor')
        if term_type == 'constant' and factor is None:
            raise ValidationError({'factor': 'Ingrese el valor de la constante.'})
        if term_type == 'absorbance':
            analytical_method = self.analytical_method or getattr(
                self.instance, 'analytical_method', None)
            exists = AnalyticalMethodCalculate.objects.filter(
                analytical_method=analytical_method
            ).exclude(absorbance__isnull=True).exclude(absorbance='').exists()
            if not exists:
                raise ValidationError(
                    {'term_type': 'Registra primero la Absorbancia del método.'})
        return cleaned_data

    def save(self, commit=True):
        """Guarda el término: crea/marca los básicos, la absorbancia o la constante."""
        data = {}
        try:
            if self.is_valid():
                term_type = self.cleaned_data.get('term_type')
                operation = self.cleaned_data.get('operation') or None
                consecutive = self.cleaned_data.get('consecutive')
                analytical_method = self.analytical_method or self.instance.analytical_method

                if term_type == 'basic':
                    basic_rows = AnalyticalMethodCalculate.objects.filter(
                        analytical_method=analytical_method
                    ).filter(
                        Q(gross_weight__isnull=False) | Q(weight_of_filter__isnull=False) |
                        Q(sample_quantity__isnull=False))
                    if basic_rows.exists():
                        basic_rows.update(term_type='basic', operation=operation, consecutive=consecutive)
                        data = basic_rows.first()
                    else:
                        data = AnalyticalMethodCalculate.objects.create(
                            analytical_method=analytical_method,
                            weight_of_filter='Peso Filtro', position='Numerador',
                            term_type='basic', operation=operation, consecutive=consecutive)
                        AnalyticalMethodCalculate.objects.create(
                            analytical_method=analytical_method,
                            gross_weight='Peso Filtro + Residuo', position='Numerador',
                            term_type='basic', operation=operation, consecutive=consecutive)
                        AnalyticalMethodCalculate.objects.create(
                            analytical_method=analytical_method,
                            sample_quantity='Peso de Muestra', position='Denominador',
                            term_type='basic', operation=operation, consecutive=consecutive)
                        AnalyticalMethodCalculate.objects.create(
                            analytical_method=analytical_method,
                            factor=100, position='Numerador')
                elif term_type == 'absorbance':
                    absorbance_row = AnalyticalMethodCalculate.objects.filter(
                        analytical_method=analytical_method
                    ).exclude(absorbance__isnull=True).exclude(absorbance='').first()
                    absorbance_row.term_type = 'absorbance'
                    absorbance_row.operation = operation
                    absorbance_row.consecutive = consecutive
                    absorbance_row.save()
                    data = absorbance_row
                else:
                    instance = super().save(commit=False)
                    instance.term_type = 'constant'
                    instance.analytical_method = analytical_method
                    instance.save()
                    data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Formulario de Operación para AnalyticalMethodCalculate
class AnalyticalMethodCalculateOperationForm(ModelForm):
    """Formulario para crear cálculos con operaciones (+, −, ×, ÷) en el método analítico."""

    def __init__(self, *args, **kwargs):
        self.analytical_method = kwargs.pop('analytical_method', None)
        super().__init__(*args, **kwargs)

        std_ids = AnalyticalMethodSolutionStd.objects.filter(
            analytical_method=self.analytical_method).values_list('solution_std', flat=True)
        self.fields['sln_std_base'].queryset = SolutionStdBase.objects.filter(pk__in=std_ids)

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'factor': 'col-md-2',
            'position': 'col-md-2',
            'sample_quantity': 'col-md-2',
            'variable': 'col-md-3',
            'sln_std_base': 'col-md-4',
            'subtract_blank': 'col-md-2',
            'operation': 'col-md-3',
        }
        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-4')

    class Meta:
        model = AnalyticalMethodCalculate
        fields = ['factor', 'position', 'sample_quantity', 'variable', 'sln_std_base', 'subtract_blank']
        widgets = {
            'factor': TextInput(attrs={'class': 'form-control'}),
            'position': Select(attrs={'class': 'form-control'}, choices=POSITION),
            'sample_quantity': TextInput(attrs={'class': 'form-control'}),
            'variable': TextInput(attrs={'class': 'form-control'}),
            'sln_std_base': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'subtract_blank': Select(attrs={'class': 'form-control'}, choices=BOOLEAN),
        }

    def save(self, commit=True):
        data = {}
        try:
            if self.is_valid():
                instance = super().save(commit=False)
                if self.analytical_method:
                    instance.analytical_method = self.analytical_method
                instance.save()
                data = instance
            else:
                data['error'] = self.errors
        except Exception as e:
            data['error'] = str(e)
        return data
