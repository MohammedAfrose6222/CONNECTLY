"""
Django signals to automatically create a Profile for every new User.
"""
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Ensure every newly created user gets an associated Profile."""
    if created:
        full_name = instance.get_full_name().strip()
        Profile.objects.get_or_create(
            user=instance,
            defaults={"full_name": full_name},
        )


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Keep profile existence guaranteed on user save."""
    if not hasattr(instance, "profile"):
        Profile.objects.get_or_create(
            user=instance,
            defaults={"full_name": instance.get_full_name().strip()},
        )
