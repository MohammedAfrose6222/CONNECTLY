"""
Database models for the Connectly social media platform.

Models:
    - Profile: Extended user profile (1-to-1 with Django's built-in User).
    - Post: User posts containing a caption and/or uploaded image.
    - Comment: Comments made by users on posts.
    - Like: Unique like relationship between a user and a post.
    - Follow: Unique directed follow relationship between two users.
"""
import uuid
import os
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.templatetags.static import static
from django.urls import reverse

from .validators import validate_image_file


def avatar_upload_path(instance, filename):
    """Generate a unique, safe file path for profile pictures."""
    ext = os.path.splitext(filename)[1].lower() or ".jpg"
    return f"profiles/{instance.user.username}_{uuid.uuid4().hex[:8]}{ext}"


def post_image_upload_path(instance, filename):
    """Generate a unique, safe file path for post images."""
    ext = os.path.splitext(filename)[1].lower() or ".jpg"
    return f"posts/{instance.author.username}_{uuid.uuid4().hex[:10]}{ext}"


class Profile(models.Model):
    """Stores public profile details for each Connectly user."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    full_name = models.CharField(max_length=120, blank=True)
    bio = models.TextField(max_length=300, blank=True)
    location = models.CharField(max_length=100, blank=True)
    avatar = models.ImageField(
        upload_to=avatar_upload_path,
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["user__username"]

    def __str__(self):
        return f"@{self.user.username}"

    @property
    def display_name(self):
        return self.full_name.strip() or self.user.get_full_name().strip() or self.user.username

    @property
    def avatar_url(self):
        if self.avatar and hasattr(self.avatar, "url"):
            try:
                return self.avatar.url
            except ValueError:
                pass
        return static("images/default-avatar.svg")

    @property
    def followers_count(self):
        return self.user.follower_relations.count()

    @property
    def following_count(self):
        return self.user.following_relations.count()

    @property
    def posts_count(self):
        return self.user.posts.count()

    def get_absolute_url(self):
        return reverse("social:profile", kwargs={"username": self.user.username})


class Post(models.Model):
    """A social media post published by a user."""

    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    caption = models.TextField(max_length=2200, blank=True)
    image = models.ImageField(
        upload_to=post_image_upload_path,
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"]),
            models.Index(fields=["author", "-created_at"]),
        ]

    def __str__(self):
        preview = (self.caption[:40] + "...") if len(self.caption) > 40 else self.caption
        return f"Post #{self.pk} by @{self.author.username}: {preview or '[Image]'}"

    def clean(self):
        if not self.caption.strip() and not self.image:
            raise ValidationError("Please add a caption or upload an image for your post.")

    @property
    def likes_count(self):
        return self.likes.count()

    @property
    def comments_count(self):
        return self.comments.count()

    def get_absolute_url(self):
        return reverse("social:post_detail", kwargs={"pk": self.pk})


class Comment(models.Model):
    """A comment left on a post."""

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    content = models.TextField(max_length=600)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["post", "created_at"]),
        ]

    def __str__(self):
        return f"Comment by @{self.author.username} on Post #{self.post_id}"


class Like(models.Model):
    """Represents a single user liking a single post (no duplicates allowed)."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "post"],
                name="unique_user_post_like",
            )
        ]

    def __str__(self):
        return f"@{self.user.username} likes Post #{self.post_id}"


class Follow(models.Model):
    """Represents `follower` following `following` (unique, no self-follow)."""

    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="following_relations",
    )
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="follower_relations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["follower", "following"],
                name="unique_follow_relationship",
            ),
            models.CheckConstraint(
                condition=~Q(follower=F("following")),
                name="prevent_self_follow",
            ),
        ]

    def clean(self):
        if self.follower_id and self.following_id and self.follower_id == self.following_id:
            raise ValidationError("You cannot follow yourself.")

    def __str__(self):
        return f"@{self.follower.username} follows @{self.following.username}"
