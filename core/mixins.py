"""Mixins de validación para vistas basadas en clases de Django.

Actualmente incluye ``ValidatePermissionRequiredMixin``, que verifica
que el usuario autenticado posea los permisos requeridos antes de
acceder a una vista.
"""

from django.db.models import Q
from django.shortcuts import redirect
from django.urls import reverse_lazy


def scope_queryset_by_laboratory(queryset, laboratory):
    """Filtra un queryset por el laboratorio/planta activo cuando la relación es conocida.

    Si el modelo no tiene una relación de planta identificable, retorna el queryset
    original para no romper vistas que no son de laboratorio (usuarios, empresa, etc.).
    """
    if laboratory is None:
        return queryset.none()

    model = queryset.model
    field_names = {field.name for field in model._meta.get_fields()}
    site = laboratory.site

    if 'laboratory' in field_names:
        return queryset.filter(laboratory=laboratory)
    if 'analytical_method' in field_names:
        return queryset.filter(analytical_method__laboratory=laboratory)
    if 'site' in field_names:
        return queryset.filter(site=site)
    if 'reagent' in field_names:
        return queryset.filter(reagent__site=site)
    if 'solute_reagent_base' in field_names:
        return queryset.filter(solute_reagent_base__site=site)
    if 'solute_std_base' in field_names:
        return queryset.filter(solute_std_base__site=site)
    if 'equipment_instrumental' in field_names:
        return queryset.filter(equipment_instrumental__laboratory=laboratory)
    if 'equipment' in field_names:
        return queryset.filter(equipment__laboratory=laboratory)
    if 'condition' in field_names:
        return queryset.filter(condition__laboratory=laboratory)
    if 'product' in field_names:
        return queryset.filter(product__site=site)
    if 'sampling_point' in field_names:
        return queryset.filter(sampling_point__product__site=site)
    if 'group_sampling' in field_names or 'point_sampling' in field_names:
        return queryset.filter(
            Q(group_sampling__sampling_point__product__site=site) |
            Q(point_sampling__product__site=site)
        )
    if 'sampling_analysis' in field_names:
        return queryset.filter(
            Q(sampling_analysis__sampling_process__group_sampling__sampling_point__product__site=site) |
            Q(sampling_analysis__sampling_process__point_sampling__product__site=site)
        )
    if 'sampling_process' in field_names:
        return queryset.filter(
            Q(sampling_process__group_sampling__sampling_point__product__site=site) |
            Q(sampling_process__point_sampling__product__site=site)
        )
    if 'solution_inventory' in field_names:
        return queryset.filter(solution_inventory__laboratory=laboratory)
    if 'solution_to_standardize' in field_names:
        return queryset.filter(solution_to_standardize__laboratory=laboratory)
    if 'reagent_inventory' in field_names:
        return queryset.filter(reagent_inventory__reagent__site=site)
    if 'solution_base' in field_names:
        return queryset.filter(solution_base__solute_reagent_base__site=site)
    if 'solution_stb_base_to_standardize' in field_names:
        return queryset.filter(solution_stb_base_to_standardize__solute_std_base__site=site)
    return queryset


class ActiveLaboratoryQuerysetMixin:
    """Filtra las consultas de detalle/edición/borrado por el laboratorio activo."""

    def get_queryset(self):
        """Aplica el alcance de planta antes de resolver el objeto."""
        queryset = super().get_queryset()
        return scope_queryset_by_laboratory(
            queryset, getattr(self.request, 'active_laboratory', None))


class ValidatePermissionRequiredMixin(object):
    """
    Mixin para validar permisos de usuario en vistas basadas en clases.
    """
    permission_required = ''
    url_redirect = None

    def get_perms(self):
        """Retorna una tupla con los permisos requeridos por la vista."""
        if isinstance(self.permission_required, str):
            perms = (self.permission_required,)
        else:
            perms = self.permission_required
        return perms

    def get_url_redirect(self):
        """Retorna la URL a la que se redirige si el usuario no tiene permisos."""
        if self.url_redirect is None:
            return reverse_lazy('start:notperms')
        return self.url_redirect

    def dispatch(self, request, *args, **kwargs):
        """Verifica permisos antes de ejecutar la vista; redirige si no tiene acceso."""
        if request.user.has_perms(self.get_perms()):
            return super().dispatch(request, *args, **kwargs)
        return redirect(self.get_url_redirect())
