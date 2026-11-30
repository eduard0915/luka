"""Señales de Django para la aplicación de usuarios."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from core.user.models import Training


# Registrar actualizado en capacitación
@receiver(post_save, sender=Training)
def update_training(sender, instance, **kwargs):
    """Actualiza el estado de capacitaciones previas a 'Actualizado' cuando se registra una nueva del mismo tipo."""
    if instance.training_status == 'Vencido':
        return

    previous = Training.objects.filter(
        description_training=instance.description_training,
        user=instance.user,
    ).exclude(pk=instance.pk).filter(date_training__lte=instance.date_training)
    previous.update(training_status='Actualizado')
