"""Formularios de la aplicación de reactivos para el sistema PadLims.

Define los formularios basados en modelos para la creación, edición y
transferencia de reactivos, inventario de reactivos y transacciones.
"""

from crum import get_current_user
from django import forms
from django.forms import ModelForm, TextInput, FileInput, Select, DateInput, NumberInput, CheckboxInput
from django.utils import timezone

from core.reagent.models import Reagent, TransactionReagent, InventoryReagent
from core.solution.models import SolutionStdBase


UMB = [('', '-----'), ('mL', 'Mililitro'), ('g', 'Gramo')]
BOOLEAN = [(False, 'No'), (True, 'Si')]
UNIT_PURITY = [('', '-----'), ('%', '%'), ('mg/L', 'mg/L'), ('g/L', 'g/L'), ('M', 'M'), ('N', 'N'), ('ppm', 'ppm'), ('ppb', 'ppb')]
REGISTRY_TYPE = [('', '-----'), ('Uso', 'Uso'), ('Ajuste de Salida', 'Ajuste de Salida'), ('Ajuste de Entrada', 'Ajuste de Entrada')]


class ReagentForm(ModelForm):
    """Formulario para la creación y edición de reactivos."""

    def __init__(self, *args, **kwargs):
        """Inicializa el formulario configurando atributos de campos y clases CSS."""
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'site': 'col-md-2',
            'description_reagent': 'col-md-5',
            'umb': 'col-md-2',
            'purity_unit': 'col-md-2',
            'molecular_weight': 'col-md-2',
            'gram_equivalent': 'col-md-2',
            'volumetric': 'col-md-2',
            'solvent': 'col-md-2',
            'density_enable': 'col-md-2',
            'standard': 'col-md-2',
            'ready_to_use': 'col-md-2',
            'sig_figs_solution': 'col-md-2',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = Reagent
        fields = [
            'description_reagent', 'umb', 'manufacturer', 'site', 'technical_sheet', 'purity_unit',
            'molecular_weight', 'gram_equivalent', 'volumetric', 'solvent', 'density_enable',
            'standard', 'ready_to_use', 'sig_figs_solution']
        widgets = {
            'description_reagent': TextInput(attrs={'class': 'form-control', 'required': True}),
            'manufacturer': TextInput(attrs={'class': 'form-control', 'required': True}),
            'molecular_weight': TextInput(attrs={'class': 'form-control', 'required': True}),
            'gram_equivalent': TextInput(attrs={'class': 'form-control', 'required': True}),
            'sig_figs_solution': TextInput(attrs={'class': 'form-control', 'required': True}),
            'technical_sheet': FileInput(attrs={'class': 'form-control', 'type': 'file'}),
            'site': Select(attrs={'class': 'form-control', 'required': True}),
            'umb': Select(attrs={'class': 'form-control', 'required': True}, choices=UMB),
            'purity_unit': Select(attrs={'class': 'form-control', 'required': True}, choices=UNIT_PURITY),
            'volumetric': Select(attrs={'class': 'form-control', 'required': True}, choices=BOOLEAN),
            'solvent': Select(attrs={'class': 'form-control', 'required': True}, choices=BOOLEAN),
            'density_enable': Select(attrs={'class': 'form-control', 'required': True}, choices=BOOLEAN),
            'standard': Select(attrs={'class': 'form-control', 'required': True}, choices=BOOLEAN),
            'ready_to_use': Select(attrs={'class': 'form-control', 'required': True}, choices=BOOLEAN),
        }

    def save(self, commit=True):
        """Guarda el formulario y retorna un diccionario con el resultado."""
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


class InventoryReagentForm(ModelForm):
    """Formulario para el registro de entrada de reactivos al inventario."""

    def __init__(self, *args, **kwargs):
        """Inicializa el formulario ajustando el queryset y etiquetas según el usuario y el reactivo."""
        super().__init__(*args, **kwargs)
        user = get_current_user()

        self.fields['reagent'].queryset = Reagent.objects.filter(enable_reagent=True, site_id=user.active_laboratory.site.id)

        if self.instance.pk:
            try:
                if self.instance.reagent:
                    self.fields['quantity_stock'].label = f"Cantidad ({self.instance.reagent.umb})"
                    self.fields['purity'].label = f"Pureza ({self.instance.reagent.purity_unit})"
            except Reagent.DoesNotExist:
                pass

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {
            'reagent': 'col-md-5',
            'quantity_stock': 'col-md-2',
            'batch_number': 'col-md-2',
            'purity': 'col-md-2',
            'certificate_quality': 'col-md-6',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = InventoryReagent
        fields = ['reagent', 'quantity_stock', 'batch_number', 'date_expire', 'purity', 'certificate_quality', 'density']
        widgets = {
            'quantity_stock': TextInput(attrs={'class': 'form-control', 'required': True}),
            'purity': TextInput(attrs={'class': 'form-control', 'required': True}),
            'certificate_quality': FileInput(attrs={'class': 'form-control', 'required': True}),
            'reagent': Select(attrs={'class': 'form-control select2', 'required': True, 'placeholder': 'Seleccione un reactivo'}),
            'batch_number': TextInput(attrs={'class': 'form-control', 'required': True}),
            'density': TextInput(attrs={'class': 'form-control', 'required': True}),
            'date_expire': DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'required': True, 'type': 'text', 'data-datepicker': '1', 'placeholder': 'yyyy-mm-dd'}),
        }

    def save(self, commit=True):
        """Guarda el formulario y retorna un diccionario con el resultado."""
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


class InventoryReagentTransferForm(ModelForm):
    """Formulario de solo lectura para el traslado de inventario de reactivo a solución estándar."""

    def __init__(self, *args, **kwargs):
        """Inicializa el formulario configurando campos como solo lectura y ajustando etiquetas."""
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.reagent:
            self.fields['quantity_stock'].label = f"Cantidad ({self.instance.reagent.umb})"
            self.fields['purity'].label = f"Pureza ({self.instance.reagent.purity_unit})"

        for field_name, field in self.fields.items():
            field.widget.attrs['autocomplete'] = 'off'
            field.widget.attrs['readonly'] = True
            if isinstance(field.widget, Select):
                field.widget.attrs['style'] = 'pointer-events: none;'
                field.widget.attrs['tabindex'] = '-1'

        col_classes = {
            'reagent': 'col-md-6',
            'quantity_stock': 'col-md-2',
            'purity': 'col-md-2',
            'batch_number': 'col-md-2',
        }

        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = InventoryReagent
        fields = ['reagent', 'quantity_stock', 'batch_number', 'purity']
        widgets = {
            'reagent': Select(attrs={'class': 'form-control', 'readonly': True}),
            'quantity_stock': TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'batch_number': TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'purity': TextInput(attrs={'class': 'form-control', 'readonly': True}),
        }


class TransactionReagentForm(ModelForm):
    """Formulario para la creación de transacciones de reactivo (uso, ajustes)."""

    def __init__(self, *args, **kwargs):
        """Inicializa el formulario extrayendo el inventario desde los kwargs."""
        self.invent = kwargs.pop('invent')
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = TransactionReagent
        fields = ['reagent_inventory', 'date_transaction', 'quantity', 'type_transaction', 'detail_transaction']
        widgets = {
            'reagent_inventory': Select(attrs={'class': 'form-control', 'required': True}),
            'type_transaction': Select(attrs={'class': 'form-control', 'required': True}, choices=REGISTRY_TYPE),
            'date_transaction': DateInput(attrs={'class': 'form-control', 'required': True, 'type': 'date'}),
            'quantity': NumberInput(attrs={'class': 'form-control', 'required': True, 'min': '0'}),
            'detail_transaction': TextInput(attrs={'class': 'form-control', 'required': True}),
        }

    def save(self, commit=True):
        """Guarda la transacción asociada al inventario de reactivo y retorna un diccionario."""
        data = {}
        form = super()
        try:
            if form.is_valid():
                data = form.save(commit=False)
                data.reagent_inventory_id = self.invent.id
                data.save()
            else:
                data['error'] = form.errors
        except Exception as e:
            data['error'] = str(e)
        return data


class TransactionReagentUpdateForm(ModelForm):
    """Formulario para la actualización de transacciones de reactivo."""

    def __init__(self, *args, **kwargs):
        """Inicializa el formulario configurando el autocompletado de los campos."""
        super().__init__(*args, **kwargs)
        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

    class Meta:
        model = TransactionReagent
        fields = ['reagent_inventory', 'date_transaction']
        widgets = {
            'reagent_inventory': Select(attrs={'class': 'form-control', 'required': True}),
            'date_transaction': DateInput(attrs={'class': 'form-control', 'required': True, 'type': 'date'}),
        }

    def save(self, commit=True):
        """Guarda el formulario y retorna un diccionario con el resultado."""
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


# Registro de uso de Reactivo en análisis de muestra
class TransactionReagentAnalysisForm(ModelForm):
    """Formulario para registrar el uso de un reactivo de inventario en un análisis."""

    def __init__(self, *args, **kwargs):
        """Filtra el inventario relacionado con el reactivo del método analítico."""
        self.analytical_method_reagent = kwargs.pop('analytical_method_reagent')
        super().__init__(*args, **kwargs)

        user = get_current_user()
        inventory_qs = InventoryReagent.objects.filter(
            reagent=self.analytical_method_reagent.reagent,
            quantity_stock__gt=0,
            date_expire__gte=timezone.localdate(),
        )
        if user and user.active_laboratory:
            inventory_qs = inventory_qs.filter(reagent__site=user.active_laboratory.site)
        self.fields['reagent_inventory'].queryset = inventory_qs.select_related('reagent')

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {'reagent_inventory': 'col-md-8', 'quantity': 'col-md-4'}
        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = TransactionReagent
        fields = ['reagent_inventory', 'quantity']
        widgets = {
            'reagent_inventory': Select(attrs={'class': 'form-control', 'required': True}),
            'quantity': NumberInput(attrs={'class': 'form-control', 'required': True, 'step': 'any', 'min': '0'}),
        }

    def clean(self):
        """Valida que la cantidad no exceda el stock disponible del inventario seleccionado."""
        cleaned_data = super().clean()
        inventory = cleaned_data.get('reagent_inventory')
        quantity = cleaned_data.get('quantity')
        if inventory is not None and quantity is not None:
            available = inventory.quantity_stock or 0
            if quantity <= 0:
                self.add_error('quantity', 'La cantidad debe ser mayor que cero')
            elif quantity > available:
                self.add_error(
                    'quantity',
                    f'La cantidad ingresada ({quantity} {inventory.reagent.umb}) '
                    f'excede el stock disponible ({available} {inventory.reagent.umb})',
                )
        return cleaned_data


# Edición de uso de Reactivo en análisis de muestra
class TransactionReagentAnalysisUpdateForm(ModelForm):
    """Formulario para editar el uso de un reactivo registrado en un análisis."""

    def __init__(self, *args, **kwargs):
        """Filtra el inventario del mismo reactivo e incluye el inventario actual de la transacción."""
        super().__init__(*args, **kwargs)

        user = get_current_user()
        inventory_qs = InventoryReagent.objects.none()
        if self.instance and self.instance.pk:
            inventory_qs = InventoryReagent.objects.filter(reagent=self.instance.reagent_inventory.reagent)
            if user and user.active_laboratory:
                inventory_qs = inventory_qs.filter(reagent__site=user.active_laboratory.site)
            inventory_qs = inventory_qs | InventoryReagent.objects.filter(pk=self.instance.reagent_inventory_id)
        self.fields['reagent_inventory'].queryset = inventory_qs.select_related('reagent')

        for form in self.visible_fields():
            form.field.widget.attrs['autocomplete'] = 'off'

        col_classes = {'reagent_inventory': 'col-md-8', 'quantity': 'col-md-4'}
        for field_name, field in self.fields.items():
            field.col_class = col_classes.get(field_name, 'col-md-3')

    class Meta:
        model = TransactionReagent
        fields = ['reagent_inventory', 'quantity']
        widgets = {
            'reagent_inventory': Select(attrs={'class': 'form-control', 'required': True}),
            'quantity': NumberInput(attrs={'class': 'form-control', 'required': True, 'step': 'any', 'min': '0'}),
        }

    def clean(self):
        """Valida la cantidad considerando lo ya descontado por esta transacción."""
        cleaned_data = super().clean()
        inventory = cleaned_data.get('reagent_inventory')
        quantity = cleaned_data.get('quantity')
        if inventory is not None and quantity is not None:
            available = inventory.quantity_stock or 0
            if self.instance and self.instance.pk and inventory.pk == self.instance.reagent_inventory_id:
                available += self.instance.quantity or 0
            if quantity <= 0:
                self.add_error('quantity', 'La cantidad debe ser mayor que cero')
            elif quantity > available:
                self.add_error(
                    'quantity',
                    f'La cantidad ingresada ({quantity} {inventory.reagent.umb}) '
                    f'excede el stock disponible ({available} {inventory.reagent.umb})',
                )
        return cleaned_data
