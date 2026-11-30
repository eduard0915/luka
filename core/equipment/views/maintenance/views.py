"""Vistas de mantenimientos para la gestión de mantenimientos preventivos y correctivos de equipos."""

import os
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse, HttpResponse, HttpResponseRedirect
from django.template.loader import get_template
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView, DetailView
from xhtml2pdf import pisa

from core.company.models import Company
from core.equipment.forms import MaintenanceForm
from core.equipment.models import Maintenance
from core.mixins import ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin
from luka import settings


class MaintenanceListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista de listado de mantenimientos."""

    model = Maintenance
    template_name = 'maintenance/list_maintenance.html'
    permission_required = 'equipment.view_maintenance'

    def dispatch(self, request, *args, **kwargs):
        """Dispacha la solicitud HTTP aplicando la exención de CSRF."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa las solicitudes POST para la búsqueda y listado de mantenimientos."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'searchdata':
                maintenances = list(Maintenance.objects.select_related(
                    'equipment_instrumental',
                    'responsible_user'
                ).values(
                    'id',
                    'equipment_instrumental__code_equipment',
                    'equipment_instrumental__description_equipment',
                    'date_maintenance',
                    'type_maintenance',
                    'maintenance_by',
                    'responsible_user__first_name',
                    'responsible_user__last_name',
                    'file_maintenance',
                    'next_date_maintenance',
                    'maintenance_next_completed'
                ).order_by('-date_maintenance'))

                for m in maintenances:
                    first_name = m.get('responsible_user__first_name', '') or ''
                    last_name = m.get('responsible_user__last_name', '') or ''
                    code_eq = m.get('equipment_instrumental__code_equipment', '') or ''
                    description_eq = m.get('equipment_instrumental__description_equipment', '') or ''
                    m['equipment'] = f"{code_eq} - {description_eq}"
                    m['responsible_user__full_name'] = f"{first_name} {last_name}".strip()
                    m['has_file'] = bool(m.get('file_maintenance'))

                return JsonResponse(maintenances, safe=False)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega datos de contexto adicionales para la plantilla de listado."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Listado de Mantenimientos'
        context['create_url'] = reverse_lazy('equipment:create_maintenance')
        context['entity'] = 'Mantenimientos'
        context['div'] = '12'
        context['icon'] = 'fa-solid fa-tools'
        return context


class MaintenanceExpireListView(LoginRequiredMixin, ValidatePermissionRequiredMixin, ListView):
    """Vista de listado de mantenimientos vencidos pendientes por completar."""

    model = Maintenance
    template_name = 'maintenance/list_maintenance.html'
    permission_required = 'equipment.view_maintenance'

    def dispatch(self, request, *args, **kwargs):
        """Dispacha la solicitud HTTP aplicando la exención de CSRF."""
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa las solicitudes POST para la búsqueda de mantenimientos vencidos del usuario actual."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'searchdata':
                maintenances = list(Maintenance.objects.select_related(
                    'equipment_instrumental',
                    'responsible_user'
                ).values(
                    'id',
                    'equipment_instrumental__code_equipment',
                    'equipment_instrumental__description_equipment',
                    'date_maintenance',
                    'type_maintenance',
                    'maintenance_by',
                    'responsible_user__first_name',
                    'responsible_user__last_name',
                    'file_maintenance',
                    'next_date_maintenance',
                    'maintenance_next_completed'
                ).filter(maintenance_next_completed=False, responsible_user__slug=request.user.slug).order_by('-date_maintenance'))

                for m in maintenances:
                    first_name = m.get('responsible_user__first_name', '') or ''
                    last_name = m.get('responsible_user__last_name', '') or ''
                    m['responsible_user__full_name'] = f"{first_name} {last_name}".strip()
                    m['has_file'] = bool(m.get('file_maintenance'))

                return JsonResponse(maintenances, safe=False)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            data['error'] = str(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        """Agrega datos de contexto adicionales para la plantilla de listado de vencidos."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Mantenimientos Vencidos'
        context['create_url'] = reverse_lazy('equipment:create_maintenance')
        context['entity'] = 'Mantenimientos Vencidos'
        context['div'] = '12'
        context['icon'] = 'fa-solid fa-tools'
        return context


class MaintenanceCreateView(LoginRequiredMixin, ValidatePermissionRequiredMixin, CreateView):
    """Vista de creación de mantenimientos."""

    model = Maintenance
    form_class = MaintenanceForm
    template_name = 'maintenance/create_maintenance.html'
    permission_required = 'equipment.add_maintenance'

    def dispatch(self, request, *args, **kwargs):
        """Dispacha la solicitud HTTP inicializando el objeto como nulo."""
        self.object = None
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la solicitud POST para registrar un nuevo mantenimiento."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'add':
                form = MaintenanceForm(request.POST, request.FILES)
                if form.is_valid():
                    self.object = form.save()
                    messages.success(request, f'Mantenimiento registrado satisfactoriamente!')
                    data['success'] = True
                    data['redirect_url'] = self.get_success_url()
                else:
                    error_messages = []
                    for field, errors in form.errors.items():
                        field_label = form.fields.get(field, {}).label or field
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
        """Retorna la URL de redirección después de crear un mantenimiento."""
        return reverse('equipment:list_maintenance')

    def get_context_data(self, **kwargs):
        """Agrega datos de contexto adicionales para la plantilla de creación."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Registrar Mantenimiento'
        context['action'] = 'add'
        context['entity'] = 'Mantenimientos'
        context['div'] = '12'
        context['icon'] = 'fa-solid fa-tools'
        context['list_url'] = reverse_lazy('equipment:list_maintenance')
        return context


class MaintenanceUpdateView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, UpdateView):
    """Vista de edición de mantenimientos."""

    model = Maintenance
    form_class = MaintenanceForm
    template_name = 'maintenance/update_maintenance.html'
    permission_required = 'equipment.change_maintenance'

    def dispatch(self, request, *args, **kwargs):
        """Dispacha la solicitud HTTP obteniendo el objeto a editar."""
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Procesa la solicitud POST para actualizar un mantenimiento existente."""
        data = {}
        try:
            action = request.POST.get('action')
            if action == 'edit':
                form = MaintenanceForm(request.POST, request.FILES, instance=self.object)
                if form.is_valid():
                    self.object = form.save()
                    messages.success(request, f'Mantenimiento editado satisfactoriamente!')
                    data['success'] = True
                    data['redirect_url'] = self.get_success_url()
                else:
                    error_messages = []
                    for field, errors in form.errors.items():
                        field_label = form.fields.get(field, {}).label or field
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
        """Retorna la URL de redirección después de editar un mantenimiento."""
        return reverse('equipment:list_maintenance')

    def get_context_data(self, **kwargs):
        """Agrega datos de contexto adicionales para la plantilla de edición."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Editar Mantenimiento'
        context['entity'] = 'Editar Mantenimiento'
        context['action'] = 'edit'
        context['div'] = '10'
        context['icon'] = 'fa-solid fa-tools'
        context['list_url'] = reverse_lazy('equipment:list_maintenance')
        context['create_url'] = reverse_lazy('equipment:create_maintenance')
        return context


class MaintenanceDetailView(LoginRequiredMixin, ActiveLaboratoryQuerysetMixin, ValidatePermissionRequiredMixin, DetailView):
    """Vista de detalle de mantenimiento."""

    model = Maintenance
    template_name = 'maintenance/detail_maintenance.html'
    permission_required = 'equipment.view_maintenance'

    def get_context_data(self, **kwargs):
        """Agrega datos de contexto adicionales para la plantilla de detalle."""
        context = super().get_context_data(**kwargs)
        context['title'] = 'Detalle de Mantenimiento'
        context['entity'] = 'Detalle Registro de Mantenimiento'
        context['icon'] = 'fa-solid fa-tools'
        context['list_url'] = reverse_lazy('equipment:list_maintenance')
        context['update_url'] = reverse_lazy('equipment:update_maintenance', kwargs={'pk': self.object.pk})
        context['pdf_url'] = reverse_lazy('equipment:maintenance_pdf', kwargs={'pk': self.object.pk})
        return context


class MaintenancePDFView(LoginRequiredMixin, ValidatePermissionRequiredMixin, View):
    """Vista de generación de reporte PDF de mantenimiento."""

    permission_required = 'equipment.view_maintenance'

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

    def get(self, request, *args, **kwargs):
        """Genera y retorna el reporte PDF de un mantenimiento específico."""
        try:
            template = get_template('maintenance/pdf_maintenance.html')
            maintenance = Maintenance.objects.get(
                pk=self.kwargs['pk'],
                equipment_instrumental__laboratory=request.user.active_laboratory,
            )
            company = Company.objects.first()

            context = {
                'maintenance': maintenance,
                'company': company,
                'title': f'Reporte de Mantenimiento: {maintenance.equipment_instrumental.code_equipment}',
                'today': timezone.now(),
            }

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

        except Maintenance.DoesNotExist:
            messages.error(request, 'El mantenimiento no existe')
        except Exception as error:
            messages.error(request, f'Error al generar el PDF: {error}')

        return HttpResponseRedirect(reverse_lazy('equipment:list_maintenance'))
