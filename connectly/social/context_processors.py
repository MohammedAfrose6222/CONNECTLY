"""
Template context processors shared across Connectly pages.
"""
from django.contrib.auth.models import User
from django.db.models import Count

from .models import Follow


def navigation_context(request):
    """Supply current user profile & suggested accounts for the desktop sidebar."""
    if not request.user.is_authenticated:
        return {}

    following_ids = list(
        Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)
    )
    suggested_users = (
        User.objects.filter(is_active=True)
        .exclude(id__in=following_ids + [request.user.id])
        .select_related("profile")
        .annotate(num_followers=Count("follower_relations"))
        .order_by("-num_followers", "-date_joined")[:4]
    )

    return {
        "suggested_users": suggested_users,
        "following_ids_set": set(following_ids),
    }
