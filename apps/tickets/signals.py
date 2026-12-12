from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from .models import Ticket


@receiver(pre_save, sender=Ticket)
def remember_ticket_changes(sender, instance, **kwargs):
    instance._audit_previous = None
    if instance.pk:
        instance._audit_previous = sender.objects.filter(pk=instance.pk).values().first()


@receiver(post_save, sender=Ticket)
def record_ticket_change(sender, instance, created, **kwargs):
    from apps.audit_logs.models import AuditLog

    if created:
        if instance.source_email_id:
            action = "generated_from_email"
            description = f"Ticket {instance.ticket_number} was generated from email {instance.source_email_id}."
        else:
            action = "created"
            description = f"Ticket {instance.ticket_number} was created."
    else:
        previous = getattr(instance, "_audit_previous", None) or {}
        changed = [field.name for field in sender._meta.concrete_fields
                   if field.attname in previous and previous[field.attname] != getattr(instance, field.attname)]
        if not changed:
            return
        action = "updated"
        description = f"Ticket {instance.ticket_number} changed: {', '.join(changed)}."
    AuditLog.objects.create(action=action, entity_type="Ticket", entity_id=str(instance.pk), description=description)
