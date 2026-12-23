import secrets

from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Company


@receiver(post_save, sender=User)
def create_company_profile(sender, instance, created, **kwargs):
    """Give every new User a Company profile with a server-issued API key.

    `created` is used rather than `instance._state.adding`: Django sets
    `_state.adding` to False before post_save fires, so in this signal it
    would never be True and no Company would be created.
    """
    if created:
        Company.objects.create(
            user=instance,
            company_name=instance.email,  # overwritten by the register view
            api_key=secrets.token_urlsafe(32),
        )
