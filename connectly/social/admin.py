from django.contrib import admin
from .models import Comment, Follow, Like, Post, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "full_name", "location", "created_at")
    search_fields = ("user__username", "full_name", "location", "bio")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "short_caption", "likes_count", "comments_count", "created_at")
    list_filter = ("created_at",)
    search_fields = ("author__username", "caption")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Caption")
    def short_caption(self, obj):
        return (obj.caption[:60] + "...") if len(obj.caption) > 60 else (obj.caption or "[Image post]")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "post", "short_content", "created_at")
    search_fields = ("author__username", "content")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Content")
    def short_content(self, obj):
        return (obj.content[:60] + "...") if len(obj.content) > 60 else obj.content


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "post", "created_at")
    list_filter = ("created_at",)


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ("id", "follower", "following", "created_at")
    list_filter = ("created_at",)
