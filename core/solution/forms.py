"""Formularios para la gestión de soluciones, soluciones estándar y estandarizaciones."""

from datetime import timedelta

from crum import get_current_user
from django.core.exceptions import ValidationError
from django.forms import ModelForm, TextInput, FileInput, Select, DateInput, NumberInput, CheckboxInput
from django.utils import timezone

from core.laboratory.models import Laboratory
from core.reagent.models import InventoryReagent, Reagent
from core.solution.models import *


CONC = [('', '-----'), ('%', '%'), ('g/L', 'g/L'), ('mg/L', 'mg/L'), ('mg/mL', 'mg/mL'), ('M', 'M'), ('N', 'N')]
BOOLEAN = [(True, 'Si'), (False, 'No')]


# Creación de Soluciones
class SolutionForm(ModelForm):
    """Formulario para la creación y edición de soluciones."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando los reactivos soluto y solvente disponibles, y asignando clases CSS."""
        super().__init__(*args, **kwargs)
        user = get_current_user()
        if user.active_laboratory:
            solute_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(), reagent__solvent=False, quantity_stock__gt=0,
                reagent__standard=False, reagent__site=user.active_laboratory.site)
        else:
            solute_qs = InventoryReagent.objects.none()
        self.fields['solute_reagent'].queryset = solute_qs
        self.fields['solute_reagent'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solute_qs
        }

        if user.active_laboratory:
            solvent_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(), reagent__solvent=True, quantity_stock__gt=0,
                reagent__standard=False, reagent__site=user.active_laboratory.site)
        else:
            solvent_qs = InventoryReagent.objects.none()
        self.fields['solvent_reagent'].queryset = solvent_qs
        self.fields['laboratory'].queryset = Laboratory.objects.filter(enable_laboratory=True)
        self.fields['solvent_reagent'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solvent_qs
        }

        if user.active_laboratory:
            self.fields['solution_base'].queryset = SolutionBase.objects.filter(
                enable_solution=True, solute_reagent_base__site=user.active_laboratory.site)
        else:
            self.fields['solution_base'].queryset = SolutionBase.objects.none()

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'code_solution': 'col-md-2',
            'solution_base': 'col-md-4',
            'solute_reagent': 'col-md-6',
            'quantity_solution': 'col-md-2',
            'solvent_reagent': 'col-md-6',
            'laboratory': 'col-md-4',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = Solution

        fields = [
            'code_solution', 'solution_base', 'solute_reagent', 'quantity_solution', 'solvent_reagent', 'laboratory']

        widgets = {
            'code_solution': TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'solute_reagent': Select(attrs={'class': 'form-control', 'required': True}),
            'solvent_reagent': Select(attrs={'class': 'form-control', 'required': True}),
            'solution_base': Select(attrs={'class': 'form-control', 'required': True}),
            'laboratory': Select(attrs={'class': 'form-control', 'required': True}),
            'quantity_solution': TextInput(attrs={'class': 'form-control', 'required': True, 'step': 'any'}),
        }

    def clean(self):
        """Validar datos y calcular cantidad de reactivo necesaria"""
        cleaned_data = super().clean()

        # Obtener campos necesarios
        solute_reagent = cleaned_data.get('solute_reagent')
        solution_base = cleaned_data.get('solution_base')
        concentration = cleaned_data.get('concentration')
        if not concentration and solution_base:
            concentration = solution_base.concentration_base
            cleaned_data['concentration'] = concentration

        concentration_unit = cleaned_data.get('concentration_unit')
        if not concentration_unit and solution_base:
            concentration_unit = solution_base.concentration_unit_base
            cleaned_data['concentration_unit'] = concentration_unit

        quantity_solution = cleaned_data.get('quantity_solution')

        # Validar correspondencia con la base
        if solution_base and solute_reagent:
            if solute_reagent.reagent_id != solution_base.solute_reagent_base_id:
                self.add_error('solute_reagent',
                               f'El reactivo seleccionado ({solute_reagent.reagent.description_reagent}) no coincide con el definido en la base ({solution_base.solute_reagent_base.description_reagent})')

        # Si falta algún campo crítico, retornar sin validar más
        if not all([solute_reagent, concentration, concentration_unit, quantity_solution]):
            return cleaned_data

        # Validar valores numéricos positivos
        if concentration <= 0:
            self.add_error('concentration', 'La concentración debe ser mayor que cero')
            return cleaned_data

        if quantity_solution <= 0:
            self.add_error('quantity_solution', 'La cantidad de solución debe ser mayor que cero')
            return cleaned_data

        # Validar propiedades del reactivo soluto
        if not solute_reagent.purity:
            self.add_error('solute_reagent', 'El reactivo seleccionado no tiene pureza definida')
            return cleaned_data

        if not solute_reagent.density:
            self.add_error('solute_reagent', 'El reactivo seleccionado no tiene densidad definida')
            return cleaned_data

        # Obtener propiedades una sola vez
        purity = solute_reagent.purity
        density = solute_reagent.density
        reagent = solute_reagent.reagent
        sig_figs = reagent.sig_figs_solution

        # Calcular base común
        base_calc = quantity_solution * density

        # Calcular quantity_reagent según la unidad de concentración
        quantity_reagent = None

        try:
            if concentration_unit == '%':
                quantity_reagent = round_sig_figs(base_calc * (concentration / purity), sig_figs)

            elif concentration_unit == 'mg/L':
                quantity_reagent = round_sig_figs(base_calc * (concentration * purity / 10000), sig_figs)

            elif concentration_unit == 'M':
                if not reagent.molecular_weight:
                    self.add_error('solute_reagent', 'El reactivo de la solución no tiene peso molecular registrado')
                    return cleaned_data
                factor = (concentration * reagent.molecular_weight) / (10 * purity)
                quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)

            elif concentration_unit == 'N':
                if not reagent.gram_equivalent:
                    self.add_error('solute_reagent', 'El reactivo seleccionado no tiene equivalente gramo registrado')
                    return cleaned_data
                factor = (concentration * reagent.gram_equivalent) / (10 * purity)
                quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)

        except Exception as e:
            self.add_error(None, f'Error al calcular la cantidad de reactivo: {str(e)}')
            return cleaned_data

        # Validar stock disponible
        if quantity_reagent is not None:
            if quantity_reagent > solute_reagent.quantity_stock:
                umb = reagent.umb
                error_message = (
                    f'La cantidad requerida ({quantity_reagent:.2f} {umb}) '
                    f'excede el stock disponible ({solute_reagent.quantity_stock:.2f} {umb})'
                )
                self.add_error('solute_reagent', error_message)
                return cleaned_data

            # Guardar el valor calculado para usarlo en save()
            cleaned_data['_quantity_reagent'] = quantity_reagent

        return cleaned_data

    def save(self, commit=True):
        """Guardar la instancia con los valores calculados"""
        instance = super().save(commit=False)

        instance.concentration = instance.solution_base.concentration_base
        instance.concentration_unit = instance.solution_base.concentration_unit_base
        instance.standardizable = instance.solution_base.standardizable

        # Usar el valor calculado en clean()
        if '_quantity_reagent' in self.cleaned_data:
            instance.quantity_reagent = self.cleaned_data['_quantity_reagent']
        else:
            solute_reagent = instance.solute_reagent
            purity = solute_reagent.purity
            density = solute_reagent.density
            sig_figs = solute_reagent.reagent.sig_figs_solution
            base_calc = instance.quantity_solution * density

            if instance.solution_base.concentration_unit_base == '%':
                instance.quantity_reagent = round(
                    base_calc * (instance.solution_base.concentration_base / purity),
                    sig_figs
                )
            elif instance.solution_base.concentration_unit_base == 'mg/L':
                instance.quantity_reagent = round(
                    base_calc * (instance.solution_base.concentration_base * purity / 10000),
                    sig_figs
                )
            elif instance.solution_base.concentration_unit_base == 'M':
                factor = (instance.solution_base.concentration_base * solute_reagent.reagent.molecular_weight) / (
                            10 * purity)
                instance.quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)
            elif instance.solution_base.concentration_unit_base == 'N':
                factor = (instance.solution_base.concentration_base * solute_reagent.reagent.gram_equivalent) / (
                            10 * purity)
                instance.quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)

        instance.quantity_solvent = float(instance.quantity_solution - instance.quantity_reagent)

        if commit:
            instance.save()

        return instance


# Edición de Soluciones
class SolutionUpdateForm(ModelForm):
    """Formulario para la edición de soluciones."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        user = get_current_user()

        if user.active_laboratory:
            solute_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(), reagent__solvent=False, quantity_stock__gt=0,
                reagent__standard=False, reagent__site=user.active_laboratory.site)
        else:
            solute_qs = InventoryReagent.objects.none()
        if self.instance and self.instance.pk and self.instance.solute_reagent_id:
            solute_qs = solute_qs | InventoryReagent.objects.filter(pk=self.instance.solute_reagent_id)

        self.fields['solute_reagent'].queryset = solute_qs
        self.fields['solute_reagent'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solute_qs
        }

        if user.active_laboratory:
            solvent_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(), reagent__solvent=True, quantity_stock__gt=0,
                reagent__standard=False, reagent__site=user.active_laboratory.site)
        else:
            solvent_qs = InventoryReagent.objects.none()
        if self.instance and self.instance.pk and self.instance.solvent_reagent_id:
            solvent_qs = solvent_qs | InventoryReagent.objects.filter(pk=self.instance.solvent_reagent_id)
        self.fields['solvent_reagent'].queryset = solvent_qs

        self.fields['laboratory'].queryset = Laboratory.objects.filter(enable_laboratory=True)
        self.fields['solvent_reagent'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solvent_qs
        }

        if user.active_laboratory:
            solution_base_qs = SolutionBase.objects.filter(enable_solution=True, solute_reagent_base__site=user.active_laboratory.site)
        else:
            solution_base_qs = SolutionBase.objects.none()
        if self.instance and self.instance.pk and self.instance.solution_base_id:
            solution_base_qs = solution_base_qs | SolutionBase.objects.filter(pk=self.instance.solution_base_id)
        self.fields['solution_base'].queryset = solution_base_qs
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'code_solution': 'col-md-2',
            'solution_base': 'col-md-4',
            'solute_reagent': 'col-md-6',
            'quantity_solution': 'col-md-2',
            'solvent_reagent': 'col-md-6',
            'laboratory': 'col-md-4',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = Solution
        fields = [
            'code_solution', 'solution_base', 'solute_reagent', 'quantity_solution', 'solvent_reagent', 'laboratory'
        ]
        widgets = {
            'code_solution': TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'solute_reagent': Select(attrs={'class': 'form-control', 'required': True}),
            'solvent_reagent': Select(attrs={'class': 'form-control', 'required': True}),
            'solution_base': Select(attrs={'class': 'form-control', 'required': True}),
            'laboratory': Select(attrs={'class': 'form-control', 'required': True}),
            'quantity_solution': TextInput(attrs={'class': 'form-control', 'required': True, 'step': 'any'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        solute_reagent = cleaned_data.get('solute_reagent')
        solution_base = cleaned_data.get('solution_base')
        concentration = cleaned_data.get('concentration')
        if not concentration and solution_base:
            concentration = solution_base.concentration_base
            cleaned_data['concentration'] = concentration

        concentration_unit = cleaned_data.get('concentration_unit')
        if not concentration_unit and solution_base:
            concentration_unit = solution_base.concentration_unit_base
            cleaned_data['concentration_unit'] = concentration_unit

        quantity_solution = cleaned_data.get('quantity_solution')

        if solution_base and solute_reagent:
            if solute_reagent.reagent_id != solution_base.solute_reagent_base_id:
                self.add_error('solute_reagent',
                               f'El reactivo seleccionado ({solute_reagent.reagent.description_reagent}) no coincide con el definido en la base ({solution_base.solute_reagent_base.description_reagent})')

        if not all([solute_reagent, concentration, concentration_unit, quantity_solution]):
            return cleaned_data

        if concentration <= 0:
            self.add_error('concentration', 'La concentración debe ser mayor que cero')
            return cleaned_data

        if quantity_solution <= 0:
            self.add_error('quantity_solution', 'La cantidad de solución debe ser mayor que cero')
            return cleaned_data

        if not solute_reagent.purity:
            self.add_error('solute_reagent', 'El reactivo seleccionado no tiene pureza definida')
            return cleaned_data

        if not solute_reagent.density:
            self.add_error('solute_reagent', 'El reactivo seleccionado no tiene densidad definida')
            return cleaned_data

        purity = solute_reagent.purity
        density = solute_reagent.density
        reagent = solute_reagent.reagent
        sig_figs = reagent.sig_figs_solution

        base_calc = quantity_solution * density

        quantity_reagent = None

        try:
            if concentration_unit == '%':
                quantity_reagent = round_sig_figs(base_calc * (concentration / purity), sig_figs)
            elif concentration_unit == 'mg/L':
                quantity_reagent = round_sig_figs(base_calc * (concentration * purity / 10000), sig_figs)
            elif concentration_unit == 'M':
                if not reagent.molecular_weight:
                    self.add_error('solute_reagent', 'El reactivo de la solución no tiene peso molecular registrado')
                    return cleaned_data
                factor = (concentration * reagent.molecular_weight) / (10 * purity)
                quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)
            elif concentration_unit == 'N':
                if not reagent.gram_equivalent:
                    self.add_error('solute_reagent', 'El reactivo seleccionado no tiene equivalente gramo registrado')
                    return cleaned_data
                factor = (concentration * reagent.gram_equivalent) / (10 * purity)
                quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)
        except Exception as e:
            self.add_error(None, f'Error al calcular la cantidad de reactivo: {str(e)}')
            return cleaned_data

        if quantity_reagent is not None:
            if quantity_reagent > solute_reagent.quantity_stock:
                umb = reagent.umb
                error_message = (
                    f'La cantidad requerida ({quantity_reagent:.2f} {umb}) '
                    f'excede el stock disponible ({solute_reagent.quantity_stock:.2f} {umb})'
                )
                self.add_error('solute_reagent', error_message)
                return cleaned_data

            cleaned_data['_quantity_reagent'] = quantity_reagent

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.concentration = instance.solution_base.concentration_base
        instance.concentration_unit = instance.solution_base.concentration_unit_base
        instance.standardizable = instance.solution_base.standardizable

        if '_quantity_reagent' in self.cleaned_data:
            instance.quantity_reagent = self.cleaned_data['_quantity_reagent']
        else:
            solute_reagent = instance.solute_reagent
            purity = solute_reagent.purity
            density = solute_reagent.density
            sig_figs = solute_reagent.reagent.sig_figs_solution
            base_calc = instance.quantity_solution * density

            if instance.solution_base.concentration_unit_base == '%':
                instance.quantity_reagent = round(
                    base_calc * (instance.solution_base.concentration_base / purity), sig_figs)
            elif instance.solution_base.concentration_unit_base == 'mg/L':
                instance.quantity_reagent = round(
                    base_calc * (instance.solution_base.concentration_base * purity / 10000), sig_figs)
            elif instance.solution_base.concentration_unit_base == 'M':
                factor = (instance.solution_base.concentration_base * solute_reagent.reagent.molecular_weight) / (10 * purity)
                instance.quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)
            elif instance.solution_base.concentration_unit_base == 'N':
                factor = (instance.solution_base.concentration_base * solute_reagent.reagent.gram_equivalent) / (10 * purity)
                instance.quantity_reagent = round_sig_figs(base_calc * factor, sig_figs)

        instance.quantity_solvent = float(instance.quantity_solution - instance.quantity_reagent)

        if commit:
            instance.save()

        return instance


# Creación de soluciones Estándar
class SolutionStandardForm(ModelForm):
    """Formulario para la creación de soluciones estándar a partir de reactivos certificados."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando los estándares y solventes del inventario, y asignando clases CSS."""
        super().__init__(*args, **kwargs)
        user = get_current_user()
        if user.active_laboratory:
            solute_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(),
                reagent__solvent=False, quantity_stock__gt=0, reagent__standard=True,
                reagent__site=user.active_laboratory.site).exclude(reagent__ready_to_use=True)
        else:
            solute_qs = InventoryReagent.objects.none()
        self.fields['solute_std'].queryset = solute_qs
        self.fields['laboratory'].queryset = Laboratory.objects.filter(enable_laboratory=True)
        self.fields['solute_std'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solute_qs
        }

        if user.active_laboratory:
            solvent_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(), reagent__solvent=True, quantity_stock__gt=0,
                reagent__site=user.active_laboratory.site)
        else:
            solvent_qs = InventoryReagent.objects.none()
        self.fields['solvent_reagent'].queryset = solvent_qs
        self.fields['solvent_reagent'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solvent_qs
        }

        if user.active_laboratory:
            self.fields['solution_std_base'].queryset = SolutionStdBase.objects.filter(
                enable_solution_std=True, solute_std_base__ready_to_use=False, solute_std_base__site=user.active_laboratory.site)
        else:
            self.fields['solution_std_base'].queryset = SolutionStdBase.objects.none()

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'code_solution_std': 'col-md-2',
            'solution_std_base': 'col-md-4',
            'solute_std': 'col-md-6',
            'quantity_solution_std': 'col-md-2',
            'solvent_reagent': 'col-md-6',
            'laboratory': 'col-md-4',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = SolutionStd
        fields = [
            'code_solution_std', 'solution_std_base', 'solute_std', 'quantity_solution_std', 'solvent_reagent',
            'laboratory'
        ]
        widgets = {
            'code_solution_std': TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'solution_std_base': Select(attrs={'class': 'form-control', 'required': True}),
            'solute_std': Select(attrs={'class': 'form-control', 'required': True}),
            'solvent_reagent': Select(attrs={'class': 'form-control'}),
            'laboratory': Select(attrs={'class': 'form-control'}),
            'quantity_solution_std': TextInput(attrs={'class': 'form-control', 'required': True, 'step': 'any'}),
        }

    def clean(self):
        """Valida que el soluto corresponda con la base seleccionada."""
        cleaned_data = super().clean()
        solution_std_base = cleaned_data.get('solution_std_base')
        solute_std = cleaned_data.get('solute_std')

        concentration_std = cleaned_data.get('concentration_std')
        if not concentration_std and solution_std_base:
            concentration_std = solution_std_base.concentration_std_base
            cleaned_data['concentration_std'] = concentration_std

        concentration_unit = cleaned_data.get('concentration_unit')
        if not concentration_unit and solution_std_base:
            concentration_unit = solution_std_base.concentration_unit_base
            cleaned_data['concentration_unit'] = concentration_unit

        if solution_std_base and solute_std:
            if solute_std.reagent_id != solution_std_base.solute_std_base_id:
                self.add_error('solute_std',
                               f'El estándar seleccionado ({solute_std.reagent.description_reagent}) no coincide con el definido en la base ({solution_std_base.solute_std_base.description_reagent})')
        return cleaned_data

    def save(self, commit=True):
        """Guarda la instancia calculando las cantidades de soluto y solvente."""
        instance = super().save(commit=False)

        instance.quantity_available_std = instance.quantity_solution_std

        # Usar los valores del formulario si están presentes, de lo contrario usar los de la base
        if not instance.concentration_std:
            instance.concentration_std = instance.solution_std_base.concentration_std_base
        if not instance.concentration_unit:
            instance.concentration_unit = instance.solution_std_base.concentration_unit_base

        if not instance.solute_std.purity:
            raise ValidationError('El reactivo seleccionado no tiene pureza definida')
        if not instance.solute_std.density:
            raise ValidationError('El reactivo seleccionado no tiene densidad definida')

        if not instance.solute_std.reagent.volumetric:
            if instance.concentration_unit == '%':
                instance.quantity_std = float(
                    instance.quantity_solution_std * (
                            instance.concentration_std / instance.solute_std.purity
                    ) * instance.solute_std.density
                )
            elif instance.concentration_unit == 'mg/L':
                instance.quantity_std = float(
                    instance.quantity_solution_std * (
                            instance.concentration_std / 10000 * instance.solute_std.purity
                    ) * instance.solute_std.density
                )
            elif instance.concentration_unit == 'M':
                if not instance.solute_std.reagent.molecular_weight:
                    raise ValidationError('El reactivo seleccionado no tiene peso molecular registrado')
                instance.quantity_std = float(
                    instance.quantity_solution_std * (
                            (
                                        instance.concentration_std * instance.solute_std.reagent.molecular_weight) /
                            (10 * instance.solute_std.purity)
                    ) * instance.solute_std.density
                )
            elif instance.concentration_unit == 'N':
                if not instance.solute_std.reagent.gram_equivalent:
                    raise ValidationError('El reactivo seleccionado no tiene equivalente gramo registrado')
                instance.quantity_std = float(
                    instance.quantity_solution_std * ((instance.concentration_std * instance.solute_std.reagent.gram_equivalent) / (10 * instance.solute_std.purity)) * instance.solute_std.density)
        else:
            instance.quantity_std = (instance.quantity_solution_std * instance.concentration_std) / instance.solute_std.purity

        instance.quantity_solvent = float(instance.quantity_solution_std - instance.quantity_std)

            # Validación de stock disponible
        if instance.quantity_std > instance.solute_std.quantity_stock:
            raise ValidationError(
                f'La cantidad requerida ({instance.quantity_std:.2f}) excede el stock disponible '
                f'({instance.solute_std.quantity_stock:.2f}) del reactivo seleccionado'
            )

        if commit:
            instance.save()

        return instance


# Edición de Soluciones Estándar
class SolutionStdUpdateForm(ModelForm):
    """Formulario para la edición de soluciones estándar."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user = get_current_user()
        if user.active_laboratory:
            solute_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(),
                reagent__solvent=False, quantity_stock__gt=0, reagent__standard=True,
                reagent__site=user.active_laboratory.site).exclude(reagent__ready_to_use=True)
        else:
            solute_qs = InventoryReagent.objects.none()
        if self.instance and self.instance.pk and self.instance.solution_std_base_id:
            solute_qs = solute_qs.filter(
                reagent_id=self.instance.solution_std_base.solute_std_base_id)
        if self.instance and self.instance.pk and self.instance.solute_std_id:
            solute_qs = solute_qs | InventoryReagent.objects.filter(pk=self.instance.solute_std_id)
        self.fields['solute_std'].queryset = solute_qs
        self.fields['laboratory'].queryset = Laboratory.objects.filter(enable_laboratory=True)
        self.fields['solute_std'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solute_qs
        }

        if user.active_laboratory:
            solvent_qs = InventoryReagent.objects.select_related('reagent').filter(
                date_expire__gte=timezone.now(), reagent__solvent=True, quantity_stock__gt=0,
                reagent__site=user.active_laboratory.site)
        else:
            solvent_qs = InventoryReagent.objects.none()
        if self.instance and self.instance.pk and self.instance.solvent_reagent_id:
            solvent_qs = solvent_qs | InventoryReagent.objects.filter(pk=self.instance.solvent_reagent_id)
        self.fields['solvent_reagent'].queryset = solvent_qs
        self.fields['solvent_reagent'].widget.attrs['data-reagents'] = {
            str(obj.id): str(obj.reagent.id) for obj in solvent_qs
        }

        if user.active_laboratory:
            solution_std_base_qs = SolutionStdBase.objects.filter(
                enable_solution_std=True, solute_std_base__ready_to_use=False, solute_std_base__site=user.active_laboratory.site)
        else:
            solution_std_base_qs = SolutionStdBase.objects.none()
        if self.instance and self.instance.pk and self.instance.solution_std_base_id:
            solution_std_base_qs = solution_std_base_qs | SolutionStdBase.objects.filter(pk=self.instance.solution_std_base_id)
        self.fields['solution_std_base'].queryset = solution_std_base_qs
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'code_solution_std': 'col-md-2',
            'solution_std_base': 'col-md-4',
            'solute_std': 'col-md-6',
            'quantity_solution_std': 'col-md-2',
            'solvent_reagent': 'col-md-6',
            'laboratory': 'col-md-4',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = SolutionStd
        fields = [
            'code_solution_std', 'solution_std_base', 'solute_std', 'quantity_solution_std', 'solvent_reagent',
            'laboratory'
        ]
        widgets = {
            'code_solution_std': TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'solution_std_base': Select(attrs={'class': 'form-control', 'required': True}),
            'solute_std': Select(attrs={'class': 'form-control', 'required': True}),
            'solvent_reagent': Select(attrs={'class': 'form-control'}),
            'laboratory': Select(attrs={'class': 'form-control'}),
            'quantity_solution_std': TextInput(attrs={'class': 'form-control', 'required': True, 'step': 'any'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        solution_std_base = cleaned_data.get('solution_std_base')
        solute_std = cleaned_data.get('solute_std')

        concentration_std = cleaned_data.get('concentration_std')
        if not concentration_std and solution_std_base:
            concentration_std = solution_std_base.concentration_std_base
            cleaned_data['concentration_std'] = concentration_std

        concentration_unit = cleaned_data.get('concentration_unit')
        if not concentration_unit and solution_std_base:
            concentration_unit = solution_std_base.concentration_unit_base
            cleaned_data['concentration_unit'] = concentration_unit

        if solution_std_base and solute_std:
            if solute_std.reagent_id != solution_std_base.solute_std_base_id:
                self.add_error('solute_std',
                               f'El estándar seleccionado ({solute_std.reagent.description_reagent}) no coincide con el definido en la base ({solution_std_base.solute_std_base.description_reagent})')
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)

        if not instance.concentration_std:
            instance.concentration_std = instance.solution_std_base.concentration_std_base
        if not instance.concentration_unit:
            instance.concentration_unit = instance.solution_std_base.concentration_unit_base

        if not instance.solute_std.purity:
            raise ValidationError('El reactivo seleccionado no tiene pureza definida')
        if not instance.solute_std.density:
            raise ValidationError('El reactivo seleccionado no tiene densidad definida')

        if not instance.solute_std.reagent.volumetric:
            if instance.concentration_unit == '%':
                instance.quantity_std = float(
                    instance.quantity_solution_std * (
                            instance.concentration_std / instance.solute_std.purity
                    ) * instance.solute_std.density
                )
            elif instance.concentration_unit == 'mg/L':
                instance.quantity_std = float(
                    instance.quantity_solution_std * (
                            instance.concentration_std / 10000 * instance.solute_std.purity
                    ) * instance.solute_std.density
                )
            elif instance.concentration_unit == 'M':
                if not instance.solute_std.reagent.molecular_weight:
                    raise ValidationError('El reactivo seleccionado no tiene peso molecular registrado')
                instance.quantity_std = float(
                    instance.quantity_solution_std * (
                            (instance.concentration_std * instance.solute_std.reagent.molecular_weight) /
                            (10 * instance.solute_std.purity)
                    ) * instance.solute_std.density
                )
            elif instance.concentration_unit == 'N':
                if not instance.solute_std.reagent.gram_equivalent:
                    raise ValidationError('El reactivo seleccionado no tiene equivalente gramo registrado')
                instance.quantity_std = float(
                    instance.quantity_solution_std * ((instance.concentration_std * instance.solute_std.reagent.gram_equivalent) / (10 * instance.solute_std.purity)) * instance.solute_std.density)
        else:
            instance.quantity_std = (instance.quantity_solution_std * instance.concentration_std) / instance.solute_std.purity

        instance.quantity_solvent = float(instance.quantity_solution_std - instance.quantity_std)

        if instance.quantity_std > instance.solute_std.quantity_stock:
            raise ValidationError(
                f'La cantidad requerida ({instance.quantity_std:.2f}) excede el stock disponible '
                f'({instance.solute_std.quantity_stock:.2f}) del reactivo seleccionado'
            )

        if commit:
            instance.save()

        return instance


# Confirmar preparación de Solución
class SolutionConfirmedForm(ModelForm):
    """Formulario para confirmar la preparación de una solución."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario ocultando la etiqueta del campo de confirmación."""
        super().__init__(*args, **kwargs)
        self.fields['preparation_confirmed'].label = ''
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = Solution
        fields = ['preparation_confirmed']
        widgets = {'preparation_confirmed': Select(attrs={'class': 'form-control', 'hidden': True}), }

    def save(self, commit=True):
        """Confirma la preparación asignando fecha, responsable y fecha de vencimiento."""
        data = {}
        form = super()
        try:
            if form.is_valid():

                instance = super().save(commit=False)
                user = get_current_user()

                instance.preparation_date = timezone.now()
                instance.preparation_confirmed = True
                instance.quantity_available_sln = instance.quantity_solution
                instance.preparated_by_id = user.id

                if instance.solution_base.stability_solution:
                    instance.expire_date_solution = instance.preparation_date + timedelta(
                        days=instance.solution_base.stability_solution)
                else:
                    raise ValidationError('El Reactivo no tiene definido Días Estabilidad en Solución')

                if commit:
                    instance.save()

                return instance
            else:
                data['error'] = form.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Confirmar Solución Estándar
class SolutionStdConfirmedForm(ModelForm):
    """Formulario para confirmar la preparación de una solución estándar."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario ocultando la etiqueta del campo de confirmación."""
        super().__init__(*args, **kwargs)
        self.fields['preparation_confirmed'].label = ''
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = SolutionStd
        fields = ['preparation_confirmed']
        widgets = {'preparation_confirmed': Select(attrs={'class': 'form-control', 'hidden': True}), }

    def save(self, commit=True):
        """Confirma la preparación de la solución estándar asignando responsable y fecha de vencimiento."""
        data = {}
        form = super()
        try:
            if form.is_valid():
                instance = super().save(commit=False)
                user = get_current_user()

                instance.preparated_std_by_id = user.id
                instance.preparation_std_date = timezone.now()
                instance.preparation_confirmed = True

                if instance.solution_std_base.stability_solution:
                    instance.expire_std_date_solution = instance.preparation_std_date + timedelta(
                        days=instance.solution_std_base.stability_solution)
                else:
                    raise ValidationError('El Reactivo no tiene Días Estabilidad definido')

                if commit:
                    instance.save()
            else:
                data['error'] = form.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Registro de Estandarización
class StandardizationForm(ModelForm):
    """Formulario para registrar la relación molar entre una solución y un estándar."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario extrayendo el reactivo de los kwargs y filtrando las soluciones estándar."""

        self.sln_std_base = kwargs.pop('sln_std_base')

        super().__init__(*args, **kwargs)
        self.fields['solution_std_base'].queryset = SolutionStdBase.objects.filter(enable_solution_std=True)
        self.fields['reagent_std'].queryset = Reagent.objects.filter(standard=True, enable_reagent=True)

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = Standardization
        fields = ['reagent_std', 'solution_std_base', 'molar_relation']
        widgets = {
            'reagent_std': Select(attrs={'class': 'form-control select2', 'required': True, 'style': 'width: 100%'}),
            'solution_std_base': Select(attrs={'class': 'form-control select2', 'required': True, 'style': 'width: 100%'}),
            'molar_relation': TextInput(attrs={'class': 'form-control', 'required': True})
        }

    def save(self, commit=True):
        """Guarda la configuración de estandarización asociada al reactivo."""
        data = {}
        form = super()
        try:
            if form.is_valid():
                data = form.save(commit=False)

                if self.sln_std_base:
                    data.solution_stb_base_to_standardize_id = self.sln_std_base.id
                data.save()
            else:
                data['error'] = form.errors
        except Exception as e:
            data['error'] = str(e)
        return data


# Edición de Registro de Estandarización
class StandardizationUpdateForm(ModelForm):
    """Formulario para editar la configuración de estandarización."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando las soluciones estándar habilitadas."""
        super().__init__(*args, **kwargs)

        self.fields['solution_std_base'].queryset = SolutionStdBase.objects.filter(enable_solution_std=True)
        self.fields['reagent_std'].queryset = Reagent.objects.filter(standard=True, enable_reagent=True)

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = Standardization
        fields = ['reagent_std', 'solution_std_base', 'molar_relation']
        widgets = {
            'reagent_std': Select(attrs={'class': 'form-control select2', 'required': True, 'style': 'width: 100%'}),
            'solution_std_base': Select(attrs={'class': 'form-control select2', 'required': True, 'style': 'width: 100%'}),
            'molar_relation': TextInput(attrs={'class': 'form-control', 'required': True})
        }

    def save(self, commit=True):
        """Guarda los cambios en la configuración de estandarización."""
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


# Registro de Estandarización
class StandardizationSolutionForm(ModelForm):
    """Formulario para registrar la estandarización de una solución contra un estándar."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario extrayendo la estandarización y la solución, y ajustando la etiqueta del estándar."""
        self.std = kwargs.pop('std')
        self.sln = kwargs.pop('sln')
        super().__init__(*args, **kwargs)

        user = get_current_user()

        if user.active_laboratory:
            if self.std.solution_std_base:
                self.fields['standard_solution'].queryset = SolutionStd.objects.filter(
                    solution_std_base=self.std.solution_std_base, quantity_available_std__gt=0, laboratory=user.active_laboratory)
                self.fields['quantity_standard'].label = 'mL de Solución a Estándarizar'
            else:
                self.fields['standard_reagent'].queryset = InventoryReagent.objects.filter(
                    quantity_stock__gt=0, reagent=self.std.reagent_std)
                self.fields['quantity_standard'].label = self.std.reagent_std.umb + ' de Estándar'
        else:
            self.fields['standard_solution'].queryset = SolutionStdBase.objects.none()

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = StandardizationSolution
        fields = ['standard_solution', 'standard_reagent', 'quantity_solution', 'quantity_standard']
        widgets = {
            'standard_solution': Select(attrs={
                'class': 'form-control select2',
                'required': True,
                'style': 'width: 100%'
            }),
            'standard_reagent': Select(attrs={
                'class': 'form-control select2',
                'required': True,
                'style': 'width: 100%'
            }),
            'quantity_standard': TextInput(attrs={'class': 'form-control', 'required': True}),
            'quantity_solution': TextInput(attrs={'class': 'form-control', 'required': True}),
        }

    def save(self, commit=True):
        """Guarda el registro de estandarización calculando la concentración real de la solución."""
        user = get_current_user()
        try:
            instance = super().save(commit=False)
            instance.solution_to_standardize_id = self.sln.id
            instance.standardized_by_id = user.id
            instance.standarization_date = timezone.now()

            target = self.sln.concentration_unit
            molar_relation = self.std.molar_relation
            pm_sln = self.sln.solute_std.reagent.molecular_weight
            pe_sln = self.sln.solute_std.reagent.gram_equivalent

            mmol_analyte = None
            meq_analyte = None

            # Cantidad de analito según la fuente del estándar
            if instance.standard_solution:
                # Caso A: el estándar es una solución estándar
                vol = float(instance.quantity_standard)
                gasto = float(instance.quantity_solution)
                unit_std = instance.standard_solution.concentration_unit
                conc_std = instance.standard_solution.concentration_std

                if unit_std == 'M':
                    mmol_analyte = (gasto * conc_std) / molar_relation
                elif unit_std == 'N':
                    meq_analyte = gasto * conc_std
                elif unit_std in ('%', 'g/L', 'mg/L', 'mg/mL'):
                    std_reagent = instance.standard_solution.solution_std_base.solute_std_base
                    pm_std = std_reagent.molecular_weight
                    if not pm_std:
                        raise ValidationError('El soluto de la solución estándar no tiene peso molecular registrado')
                    if unit_std == '%':
                        mg_std = gasto * conc_std * 10
                    elif unit_std == 'mg/L':
                        mg_std = gasto * conc_std / 1000
                    else:  # g/L o mg/mL
                        mg_std = gasto * conc_std
                    mmol_analyte = (mg_std / pm_std) / molar_relation
                else:
                    raise ValidationError(f'Unidad de concentración del estándar no soportada: {unit_std}')

            elif instance.standard_reagent:
                # Caso B: el estándar es pesado directamente (reactivo)
                vol = float(instance.quantity_solution)
                cantidad_std = float(instance.quantity_standard)
                purity = instance.standard_reagent.purity
                if not purity:
                    raise ValidationError('El estándar pesado no tiene pureza/concentración definida')
                reagent_std = instance.standard_reagent.reagent
                unit_std = reagent_std.purity_unit

                if unit_std == '%':
                    if not reagent_std.molecular_weight:
                        raise ValidationError('El estándar no tiene peso molecular registrado')
                    mmol_analyte = (cantidad_std * purity * 10 / reagent_std.molecular_weight) / molar_relation
                elif unit_std == 'M':
                    mmol_analyte = (cantidad_std * purity) / molar_relation
                elif unit_std == 'N':
                    meq_analyte = cantidad_std * purity
                elif unit_std in ('g/L', 'mg/L', 'mg/mL'):
                    if not reagent_std.molecular_weight:
                        raise ValidationError('El estándar no tiene peso molecular registrado')
                    if unit_std == 'mg/L':
                        mg_std = cantidad_std * purity / 1000
                    else:  # g/L o mg/mL
                        mg_std = cantidad_std * purity
                    mmol_analyte = (mg_std / reagent_std.molecular_weight) / molar_relation
                else:
                    raise ValidationError(f'Unidad de pureza del estándar no soportada: {unit_std}')

            else:
                raise ValidationError('Debe seleccionar una solución estándar o un estándar pesado')

            if mmol_analyte is None and meq_analyte is None:
                raise ValidationError('No fue posible determinar la cantidad de analito')

            # Concentración resultante según la unidad de la solución
            if target == 'M':
                if mmol_analyte is None:
                    if not pm_sln or not pe_sln:
                        raise ValidationError('Se requiere peso molecular y equivalente gramo del soluto de la solución')
                    mmol_analyte = meq_analyte * (pe_sln / pm_sln)
                instance.concentration_sln = round((mmol_analyte / vol), 3)
            elif target == 'N':
                if meq_analyte is None:
                    if not pm_sln or not pe_sln:
                        raise ValidationError('Se requiere peso molecular y equivalente gramo del soluto de la solución')
                    meq_analyte = mmol_analyte * (pm_sln / pe_sln)
                instance.concentration_sln = round((meq_analyte / vol), 3)
            elif target in ('%', 'g/L', 'mg/L', 'mg/mL'):
                if mmol_analyte is not None:
                    if not pm_sln:
                        raise ValidationError('El soluto de la solución no tiene peso molecular registrado')
                    mg_analyte = mmol_analyte * pm_sln
                else:
                    if not pe_sln:
                        raise ValidationError('El soluto de la solución no tiene equivalente gramo registrado')
                    mg_analyte = meq_analyte * pe_sln
                if target == '%':
                    instance.concentration_sln = round((mg_analyte / (10 * vol)), 4)
                elif target == 'mg/L':
                    instance.concentration_sln = round((mg_analyte / vol) * 1000, 4)
                else:  # g/L o mg/mL
                    instance.concentration_sln = round((mg_analyte / vol), 4)
            else:
                raise ValidationError(f'Unidad de concentración de la solución no soportada: {target}')

            if commit:
                instance.save()

            return instance
        except Exception as e:
            raise ValidationError({'error': str(e)})

    def clean(self):
        """Valida que la cantidad de estándar no exceda el stock disponible."""
        cleaned = super().clean()
        quantity_standard = cleaned.get('quantity_standard')
        standard_solution = cleaned.get('standard_solution')
        standard_reagent = cleaned.get('standard_reagent')

        if quantity_standard and standard_solution:
            stock_standard = standard_solution.quantity_solution_std
            umb = 'mL'
            if quantity_standard > stock_standard:
                raise ValidationError(
                    f'La cantidad requerida ({quantity_standard:.2f}{umb}) excede el stock disponible '
                    f'({stock_standard:.2f}{umb}) del estándar seleccionado'
                )
        elif quantity_standard and standard_reagent:
            stock_standard = standard_reagent.quantity_stock
            umb = standard_reagent.reagent.umb
            if quantity_standard > stock_standard:
                raise ValidationError(
                    f'La cantidad requerida ({quantity_standard:.2f}{umb}) excede el stock disponible '
                    f'({stock_standard:.2f}{umb}) del estándar seleccionado'
                )

        return cleaned


# Configuración de Soluciones Base
class SolutionBaseForm(ModelForm):
    """Formulario para la creación y edición de soluciones base."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando los reactivos base y asignando clases CSS a los campos."""
        super().__init__(*args, **kwargs)

        user = get_current_user()
        if user.active_laboratory:
            self.fields['solute_reagent_base'].queryset = Reagent.objects.filter(
                enable_reagent=True, solvent=False, standard=False, site=user.active_laboratory.site)
            self.fields['solvent_reagent_base'].queryset = Reagent.objects.filter(
                enable_reagent=True, solvent=True, standard=False, site=user.active_laboratory.site)
        else:
            self.fields['solute_reagent_base'].queryset = Reagent.objects.none()
            self.fields['solvent_reagent_base'].queryset = Reagent.objects.none()

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'solute_reagent_base': 'col-md-4',
            'solvent_reagent_base': 'col-md-4',
            'concentration_base': 'col-md-2',
            'concentration_unit_base': 'col-md-2',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = SolutionBase
        fields = ['solute_reagent_base', 'solvent_reagent_base', 'concentration_base', 'concentration_unit_base', 'stability_solution', 'standardizable']
        widgets = {
            'solute_reagent_base': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'solvent_reagent_base': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'concentration_base': TextInput(attrs={'class': 'form-control', 'placeholder': '0.00'}),
            'stability_solution': TextInput(attrs={'class': 'form-control', 'placeholder': '0'}),
            'concentration_unit_base': Select(attrs={'class': 'form-control'}, choices=CONC),
            'standardizable': Select(attrs={'class': 'form-control'}, choices=BOOLEAN),
        }

    def save(self, commit=True):
        """Guarda la solución base o retorna los errores de validación."""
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


# Configuración de Soluciones Estándar Base
class SolutionStdBaseForm(ModelForm):
    """Formulario para la creación y edición de soluciones estándar base."""
    def __init__(self, *args, **kwargs):
        """Inicializa el formulario filtrando los estándares base y asignando clases CSS a los campos."""
        super().__init__(*args, **kwargs)

        user = get_current_user()
        if user.active_laboratory:
            self.fields['solute_std_base'].queryset = Reagent.objects.filter(
                enable_reagent=True, solvent=False, standard=True, site=user.active_laboratory.site)
            self.fields['solvent_reagent_base'].queryset = Reagent.objects.filter(
                enable_reagent=True, solvent=True, site=user.active_laboratory.site)
        else:
            self.fields['solute_std_base'].queryset = Reagent.objects.none()
            self.fields['solvent_reagent_base'].queryset = Reagent.objects.none()
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'solute_std_base': 'col-md-4',
            'solvent_reagent_base': 'col-md-4',
            'concentration_std_base': 'col-md-2',
            'concentration_unit_base': 'col-md-2',
            'standardizable': 'col-md-2'
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = SolutionStdBase
        fields = ['solute_std_base', 'solvent_reagent_base', 'concentration_std_base', 'concentration_unit_base',
                  'stability_solution', 'standardizable', 'sig_figs_solution']
        widgets = {
            'solute_std_base': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'solvent_reagent_base': Select(attrs={'class': 'form-control select2', 'style': 'width: 100%'}),
            'concentration_std_base': TextInput(attrs={'class': 'form-control', 'placeholder': '0.00'}),
            'sig_figs_solution': TextInput(attrs={'class': 'form-control'}),
            'stability_solution': TextInput(attrs={'class': 'form-control', 'placeholder': '0'}),
            'concentration_unit_base': Select(attrs={'class': 'form-control'}, choices=CONC),
            'standardizable': Select(attrs={'class': 'form-control'}, choices=BOOLEAN),
        }

    def save(self, commit=True):
        """Guarda la solución estándar base o retorna los errores de validación."""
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


# Registro de uso de Solución en análisis de muestra
class TransactionSolutionForm(ModelForm):
    """Formulario para registrar el uso de una solución preparada en un análisis."""

    def __init__(self, *args, **kwargs):
        """Filtra las soluciones de inventario relacionadas con la solución base del método."""
        self.analytical_method_solution = kwargs.pop('analytical_method_solution')
        super().__init__(*args, **kwargs)

        user = get_current_user()
        solution_qs = Solution.objects.filter(
            solution_base=self.analytical_method_solution.solution,
            quantity_available_sln__gt=0,
            expire_date_solution__gte=timezone.now(),
        )
        if user and user.active_laboratory:
            solution_qs = solution_qs.filter(laboratory=user.active_laboratory)
        self.fields['solution_inventory'].queryset = solution_qs.select_related('solution_base')

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {'solution_inventory': 'col-md-8', 'quantity': 'col-md-4'}
        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = TransactionSolution
        fields = ['solution_inventory', 'quantity']
        widgets = {
            'solution_inventory': Select(attrs={'class': 'form-control', 'required': True}),
            'quantity': NumberInput(attrs={'class': 'form-control', 'required': True, 'step': 'any', 'min': '0'}),
        }

    def clean(self):
        """Valida que la cantidad no exceda la disponible de la solución seleccionada."""
        cleaned_data = super().clean()
        solution = cleaned_data.get('solution_inventory')
        quantity = cleaned_data.get('quantity')
        if solution is not None and quantity is not None:
            available = solution.quantity_available_sln or 0
            if quantity <= 0:
                self.add_error('quantity', 'La cantidad debe ser mayor que cero')
            elif quantity > available:
                self.add_error(
                    'quantity',
                    f'La cantidad ingresada ({quantity} mL) excede la disponible ({available} mL)',
                )
        return cleaned_data


# Edición de uso de Solución en análisis de muestra
class TransactionSolutionUpdateForm(ModelForm):
    """Formulario para editar el uso de una solución registrado en un análisis."""

    def __init__(self, *args, **kwargs):
        """Filtra las soluciones de la misma base e incluye la solución actual de la transacción."""
        super().__init__(*args, **kwargs)

        user = get_current_user()
        solution_qs = Solution.objects.none()
        if self.instance and self.instance.pk:
            solution_qs = Solution.objects.filter(solution_base=self.instance.solution_inventory.solution_base)
            if user and user.active_laboratory:
                solution_qs = solution_qs.filter(laboratory=user.active_laboratory)
            solution_qs = solution_qs | Solution.objects.filter(pk=self.instance.solution_inventory_id)
        self.fields['solution_inventory'].queryset = solution_qs.select_related('solution_base')

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {'solution_inventory': 'col-md-8', 'quantity': 'col-md-4'}
        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = TransactionSolution
        fields = ['solution_inventory', 'quantity']
        widgets = {
            'solution_inventory': Select(attrs={'class': 'form-control', 'required': True}),
            'quantity': NumberInput(attrs={'class': 'form-control', 'required': True, 'step': 'any', 'min': '0'}),
        }

    def clean(self):
        """Valida la cantidad considerando lo ya descontado por esta transacción."""
        cleaned_data = super().clean()
        solution = cleaned_data.get('solution_inventory')
        quantity = cleaned_data.get('quantity')
        if solution is not None and quantity is not None:
            available = solution.quantity_available_sln or 0
            if self.instance and self.instance.pk and solution.pk == self.instance.solution_inventory_id:
                available += self.instance.quantity or 0
            if quantity <= 0:
                self.add_error('quantity', 'La cantidad debe ser mayor que cero')
            elif quantity > available:
                self.add_error(
                    'quantity',
                    f'La cantidad ingresada ({quantity} mL) excede la disponible ({available} mL)',
                )
        return cleaned_data
