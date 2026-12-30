"""
Views for the Connectly social media platform.
"""
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import CommentForm, LoginForm, PostForm, ProfileEditForm, RegisterForm
from .models import Comment, Follow, Like, Post, Profile


def _is_ajax(request):
    """Return True if the request came from our fetch/AJAX client."""
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _annotate_posts(queryset, user):
    """
    Efficiently attach author profile, counts, liked state, and comments
    to a Post queryset to avoid N+1 database queries.
    """
    recent_comments = Comment.objects.select_related("author", "author__profile").order_by("created_at")
    return (
        queryset.select_related("author", "author__profile")
        .prefetch_related(Prefetch("comments", queryset=recent_comments, to_attr="all_comments"))
        .annotate(
            total_likes=Count("likes", distinct=True),
            total_comments=Count("comments", distinct=True),
            is_liked=Exists(Like.objects.filter(user=user, post=OuterRef("pk"))),
        )
    )


def _get_safe_redirect(request, fallback_url):
    """Validate next/referer URL before redirecting to prevent open redirects."""
    next_url = request.POST.get("next") or request.GET.get("next") or request.META.get("HTTP_REFERER")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return fallback_url


# ---------------------------------------------------------------------------
# Authentication Views
# ---------------------------------------------------------------------------

def register_view(request):
    """Register a new user account and automatically start their session."""
    if request.user.is_authenticated:
        return redirect("social:home")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome to Connectly, {user.profile.display_name}! Your account is ready.")
            return redirect("social:home")
    else:
        form = RegisterForm()

    return render(request, "social/register.html", {"form": form})


def login_view(request):
    """Authenticate an existing user using Django session-based login."""
    if request.user.is_authenticated:
        return redirect("social:home")

    next_url = request.GET.get("next") or request.POST.get("next") or ""

    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.profile.display_name}!")
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("social:home")
    else:
        form = LoginForm()

    return render(request, "social/login.html", {"form": form, "next": next_url})


@require_POST
def logout_view(request):
    """Log out the current user safely via POST with CSRF protection."""
    logout(request)
    messages.info(request, "You have been logged out safely.")
    return redirect("social:login")


# ---------------------------------------------------------------------------
# Home Feed, Explore, and Search
# ---------------------------------------------------------------------------

@login_required
def home_view(request):
    """Display the authenticated user's home feed with optional All / Following filter."""
    tab = request.GET.get("tab", "all")
    if tab not in ("all", "following"):
        tab = "all"

    following_ids = list(
        Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)
    )

    if tab == "following":
        base_qs = Post.objects.filter(Q(author_id__in=following_ids) | Q(author=request.user))
    else:
        base_qs = Post.objects.all()

    posts_qs = _annotate_posts(base_qs, request.user).order_by("-created_at")
    paginator = Paginator(posts_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "posts": page_obj.object_list,
        "tab": tab,
        "quick_post_form": PostForm(),
        "comment_form": CommentForm(),
        "following_count": len(following_ids),
        "active_nav": "home",
    }
    return render(request, "social/home.html", context)


@login_required
def explore_view(request):
    """Discover popular posts and new creators on Connectly."""
    posts_qs = _annotate_posts(Post.objects.all(), request.user).order_by(
        "-total_likes", "-total_comments", "-created_at"
    )
    paginator = Paginator(posts_qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)
    )
    creators = (
        User.objects.filter(is_active=True)
        .exclude(pk=request.user.pk)
        .select_related("profile")
        .annotate(
            num_followers=Count("follower_relations", distinct=True),
            num_posts=Count("posts", distinct=True),
        )
        .order_by("-num_followers", "-num_posts", "-date_joined")[:8]
    )

    context = {
        "page_obj": page_obj,
        "posts": page_obj.object_list,
        "creators": creators,
        "following_ids": following_ids,
        "active_nav": "explore",
    }
    return render(request, "social/explore.html", context)


@login_required
def search_view(request):
    """Search users (by username, full name, bio, location) and posts (by caption)."""
    query = request.GET.get("q", "").strip()
    users = User.objects.none()
    posts = Post.objects.none()

    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)
    )

    if query:
        users = (
            User.objects.filter(is_active=True)
            .filter(
                Q(username__icontains=query)
                | Q(profile__full_name__icontains=query)
                | Q(profile__bio__icontains=query)
                | Q(profile__location__icontains=query)
            )
            .select_related("profile")
            .annotate(
                num_followers=Count("follower_relations", distinct=True),
                num_posts=Count("posts", distinct=True),
            )
            .distinct()[:20]
        )
        posts = _annotate_posts(
            Post.objects.filter(
                Q(caption__icontains=query) | Q(author__username__icontains=query)
            ),
            request.user,
        ).order_by("-created_at")[:20]

    context = {
        "query": query,
        "users": users,
        "posts": posts,
        "following_ids": following_ids,
        "comment_form": CommentForm(),
        "active_nav": "search",
    }
    return render(request, "social/search_results.html", context)


# ---------------------------------------------------------------------------
# Profile & Follow Views
# ---------------------------------------------------------------------------

@login_required
def profile_view(request, username):
    """Show a user's profile details, stats, and published posts."""
    profile_user = get_object_or_404(User.objects.select_related("profile"), username__iexact=username)
    profile, _ = Profile.objects.get_or_create(user=profile_user)

    is_own_profile = request.user == profile_user
    is_following = False
    if not is_own_profile:
        is_following = Follow.objects.filter(
            follower=request.user,
            following=profile_user,
        ).exists()

    posts_qs = _annotate_posts(
        Post.objects.filter(author=profile_user),
        request.user,
    ).order_by("-created_at")

    view_mode = request.GET.get("view", "feed")
    if view_mode not in ("feed", "grid"):
        view_mode = "feed"

    context = {
        "profile_user": profile_user,
        "profile": profile,
        "is_own_profile": is_own_profile,
        "is_following": is_following,
        "posts": posts_qs,
        "posts_count": posts_qs.count(),
        "followers_count": profile_user.follower_relations.count(),
        "following_count": profile_user.following_relations.count(),
        "view_mode": view_mode,
        "comment_form": CommentForm(),
        "active_nav": "profile" if is_own_profile else "",
    }
    return render(request, "social/profile.html", context)


@login_required
def edit_profile_view(request):
    """Allow the logged-in user to edit their own profile details and avatar."""
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        form = ProfileEditForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated successfully.")
            return redirect("social:profile", username=request.user.username)
    else:
        form = ProfileEditForm(instance=profile, user=request.user)

    return render(
        request,
        "social/edit_profile.html",
        {
            "form": form,
            "profile": profile,
            "active_nav": "profile",
        },
    )


@login_required
def follow_list_view(request, username, list_type):
    """Display either the followers or following list for a user."""
    profile_user = get_object_or_404(User.objects.select_related("profile"), username__iexact=username)

    if list_type == "followers":
        relations = Follow.objects.filter(following=profile_user).select_related(
            "follower", "follower__profile"
        )
        listed_users = [rel.follower for rel in relations]
        title = "Followers"
    else:
        relations = Follow.objects.filter(follower=profile_user).select_related(
            "following", "following__profile"
        )
        listed_users = [rel.following for rel in relations]
        title = "Following"

    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)
    )

    context = {
        "profile_user": profile_user,
        "listed_users": listed_users,
        "list_type": list_type,
        "page_title": title,
        "following_ids": following_ids,
        "followers_count": profile_user.follower_relations.count(),
        "following_count": profile_user.following_relations.count(),
        "active_nav": "profile" if request.user == profile_user else "",
    }
    return render(request, "social/follow_list.html", context)


@login_required
@require_POST
def toggle_follow_view(request, username):
    """Follow or unfollow another user. Prevents self-follow and duplicate follows."""
    target_user = get_object_or_404(User, username__iexact=username)

    if target_user == request.user:
        if _is_ajax(request):
            return JsonResponse({"error": "You cannot follow yourself."}, status=400)
        messages.error(request, "You cannot follow yourself.")
        return redirect("social:profile", username=target_user.username)

    existing = Follow.objects.filter(follower=request.user, following=target_user).first()
    if existing:
        existing.delete()
        is_following = False
        action_msg = f"You unfollowed @{target_user.username}."
    else:
        try:
            Follow.objects.get_or_create(follower=request.user, following=target_user)
            is_following = True
            action_msg = f"You are now following @{target_user.username}."
        except IntegrityError:
            is_following = True
            action_msg = f"You are already following @{target_user.username}."

    if _is_ajax(request):
        return JsonResponse(
            {
                "status": "ok",
                "is_following": is_following,
                "followers_count": target_user.follower_relations.count(),
                "following_count": target_user.following_relations.count(),
                "current_user_following_count": request.user.following_relations.count(),
            }
        )

    messages.success(request, action_msg)
    return redirect(_get_safe_redirect(request, reverse("social:profile", args=[target_user.username])))


# ---------------------------------------------------------------------------
# Post CRUD Views
# ---------------------------------------------------------------------------

@login_required
def create_post_view(request):
    """Publish a new post with caption and/or image upload."""
    if request.method == "POST":
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            messages.success(request, "Your post has been published!")
            return redirect("social:home")
    else:
        form = PostForm()

    return render(
        request,
        "social/post_form.html",
        {
            "form": form,
            "is_edit": False,
            "active_nav": "create",
        },
    )


@login_required
def post_detail_view(request, pk):
    """Display a single post with its full comment thread."""
    post = get_object_or_404(
        _annotate_posts(Post.objects.all(), request.user),
        pk=pk,
    )
    comments = post.all_comments
    is_following_author = False
    if request.user != post.author:
        is_following_author = Follow.objects.filter(
            follower=request.user, following=post.author
        ).exists()

    return render(
        request,
        "social/post_detail.html",
        {
            "post": post,
            "comments": comments,
            "comment_form": CommentForm(),
            "is_following_author": is_following_author,
            "active_nav": "",
        },
    )


@login_required
def edit_post_view(request, pk):
    """Edit an existing post. Only the post's author is allowed."""
    post = get_object_or_404(Post, pk=pk)
    if post.author != request.user:
        messages.error(request, "You do not have permission to edit this post.")
        return HttpResponseForbidden(
            render(
                request,
                "social/error.html",
                {"code": 403, "message": "You can only edit your own posts."},
            )
        )

    if request.method == "POST":
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, "Your post has been updated.")
            return redirect("social:post_detail", pk=post.pk)
    else:
        form = PostForm(instance=post)

    return render(
        request,
        "social/post_form.html",
        {
            "form": form,
            "post": post,
            "is_edit": True,
            "active_nav": "",
        },
    )


@login_required
@require_POST
def delete_post_view(request, pk):
    """Delete a post. Only the post's author is allowed."""
    post = get_object_or_404(Post, pk=pk)
    if post.author != request.user:
        if _is_ajax(request):
            return JsonResponse({"error": "Permission denied."}, status=403)
        messages.error(request, "You can only delete your own posts.")
        return redirect("social:post_detail", pk=post.pk)

    image_name = post.image.name if post.image else None
    storage = post.image.storage if post.image else None
    post.delete()
    if image_name and storage:
        try:
            storage.delete(image_name)
        except OSError:
            pass
    messages.success(request, "Post deleted successfully.")

    if _is_ajax(request):
        return JsonResponse({"status": "deleted", "redirect_url": reverse("social:home")})

    fallback = reverse("social:home")
    referer = request.META.get("HTTP_REFERER", "")
    # Avoid redirecting back to the deleted post's detail URL
    if f"/post/{pk}/" in referer:
        return redirect(fallback)
    return redirect(_get_safe_redirect(request, fallback))


# ---------------------------------------------------------------------------
# Like & Comment Views
# ---------------------------------------------------------------------------

@login_required
@require_POST
def toggle_like_view(request, pk):
    """Like or unlike a post while preventing duplicate likes."""
    post = get_object_or_404(Post, pk=pk)
    existing_like = Like.objects.filter(user=request.user, post=post).first()

    if existing_like:
        existing_like.delete()
        is_liked = False
    else:
        try:
            Like.objects.get_or_create(user=request.user, post=post)
            is_liked = True
        except IntegrityError:
            is_liked = True

    likes_count = post.likes.count()

    if _is_ajax(request):
        return JsonResponse(
            {
                "status": "ok",
                "post_id": post.pk,
                "is_liked": is_liked,
                "likes_count": likes_count,
            }
        )

    return redirect(_get_safe_redirect(request, reverse("social:post_detail", args=[post.pk])))


@login_required
@require_POST
def add_comment_view(request, pk):
    """Add a comment to a post. Supports both AJAX and standard form POST."""
    post = get_object_or_404(Post, pk=pk)
    form = CommentForm(request.POST)

    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()

        if _is_ajax(request):
            html = render_to_string(
                "social/includes/comment_item.html",
                {"comment": comment},
                request=request,
            )
            return JsonResponse(
                {
                    "status": "ok",
                    "html": html,
                    "comment_id": comment.pk,
                    "comments_count": post.comments.count(),
                }
            )
        messages.success(request, "Comment added.")
    else:
        error_msg = form.errors.get("content", ["Unable to post comment."])[0]
        if _is_ajax(request):
            return JsonResponse({"status": "error", "error": error_msg}, status=400)
        messages.error(request, error_msg)

    return redirect(_get_safe_redirect(request, reverse("social:post_detail", args=[post.pk])))


@login_required
@require_POST
def delete_comment_view(request, pk):
    """Delete a comment. Only the comment's author is allowed."""
    comment = get_object_or_404(Comment, pk=pk)
    post = comment.post

    if comment.author != request.user:
        if _is_ajax(request):
            return JsonResponse({"error": "You can only delete your own comments."}, status=403)
        messages.error(request, "You can only delete your own comments.")
        return redirect("social:post_detail", pk=post.pk)

    comment.delete()

    if _is_ajax(request):
        return JsonResponse(
            {
                "status": "deleted",
                "comment_id": pk,
                "post_id": post.pk,
                "comments_count": post.comments.count(),
            }
        )

    messages.success(request, "Comment deleted.")
    return redirect(_get_safe_redirect(request, reverse("social:post_detail", args=[post.pk])))
