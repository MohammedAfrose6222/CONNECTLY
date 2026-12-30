"""
URL routes for the Connectly social app.
"""
from django.urls import path
from . import views

app_name = "social"

urlpatterns = [
    # Authentication
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Main Feeds & Discovery
    path("", views.home_view, name="home"),
    path("explore/", views.explore_view, name="explore"),
    path("search/", views.search_view, name="search"),

    # Profiles & Follow System
    path("profile/edit/", views.edit_profile_view, name="edit_profile"),
    path("profile/<str:username>/", views.profile_view, name="profile"),
    path(
        "profile/<str:username>/followers/",
        views.follow_list_view,
        {"list_type": "followers"},
        name="followers_list",
    ),
    path(
        "profile/<str:username>/following/",
        views.follow_list_view,
        {"list_type": "following"},
        name="following_list",
    ),
    path("profile/<str:username>/follow/", views.toggle_follow_view, name="toggle_follow"),

    # Posts
    path("post/new/", views.create_post_view, name="create_post"),
    path("post/<int:pk>/", views.post_detail_view, name="post_detail"),
    path("post/<int:pk>/edit/", views.edit_post_view, name="edit_post"),
    path("post/<int:pk>/delete/", views.delete_post_view, name="delete_post"),

    # Likes & Comments
    path("post/<int:pk>/like/", views.toggle_like_view, name="toggle_like"),
    path("post/<int:pk>/comment/", views.add_comment_view, name="add_comment"),
    path("comment/<int:pk>/delete/", views.delete_comment_view, name="delete_comment"),
]
