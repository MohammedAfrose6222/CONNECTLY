"""
Automated tests for Connectly's core models, authentication, security,
posts, comments, likes, follows, and search workflows.
"""
import io
import shutil
import tempfile
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from social.models import Comment, Follow, Like, Post, Profile

TEMP_MEDIA_ROOT = tempfile.mkdtemp(prefix="connectly_test_media_")


def tearDownModule():
    shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)


def _create_test_image(name="test.png", color=(15, 41, 74)):
    buf = io.BytesIO()
    img = Image.new("RGB", (100, 100), color)
    img.save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class ConnectlyBaseTestCase(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password="StrongPassword123!"
        )
        self.alice.profile.full_name = "Alice Wonder"
        self.alice.profile.location = "Pune"
        self.alice.profile.save()

        self.bob = User.objects.create_user(
            username="bob", email="bob@example.com", password="StrongPassword123!"
        )
        self.bob.profile.full_name = "Bob Builder"
        self.bob.profile.bio = "Django developer"
        self.bob.profile.save()


class AuthTests(ConnectlyBaseTestCase):
    def test_unauthenticated_redirect_to_login(self):
        resp = self.client.get(reverse("social:home"))
        self.assertRedirects(resp, f"{reverse('social:login')}?next=/")

    def test_register_creates_user_and_profile(self):
        resp = self.client.post(
            reverse("social:register"),
            {
                "full_name": "Charlie Dev",
                "username": "charlie.dev",
                "email": "charlie@example.com",
                "password1": "UltraSecure#99",
                "password2": "UltraSecure#99",
            },
        )
        self.assertRedirects(resp, reverse("social:home"))
        user = User.objects.get(username="charlie.dev")
        self.assertTrue(user.check_password("UltraSecure#99"))
        self.assertNotEqual(user.password, "UltraSecure#99")  # Never plaintext
        self.assertTrue(Profile.objects.filter(user=user, full_name="Charlie Dev").exists())

    def test_register_rejects_duplicate_username(self):
        resp = self.client.post(
            reverse("social:register"),
            {
                "full_name": "Alice Clone",
                "username": "ALICE",
                "email": "alice2@example.com",
                "password1": "UltraSecure#99",
                "password2": "UltraSecure#99",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(resp.context["form"], "username", "That username is already taken. Please choose another.")

    def test_login_and_logout_flow(self):
        resp = self.client.post(
            reverse("social:login"),
            {"username": "alice", "password": "StrongPassword123!"},
        )
        self.assertRedirects(resp, reverse("social:home"))

        # GET logout should not be allowed (405 Method Not Allowed)
        get_logout = self.client.get(reverse("social:logout"))
        self.assertEqual(get_logout.status_code, 405)

        # POST logout works cleanly
        post_logout = self.client.post(reverse("social:logout"))
        self.assertRedirects(post_logout, reverse("social:login"))


class ProfileTests(ConnectlyBaseTestCase):
    def test_profile_view_and_edit(self):
        self.client.force_login(self.alice)
        resp = self.client.get(reverse("social:profile", args=["alice"]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Alice Wonder")

        edit_resp = self.client.post(
            reverse("social:edit_profile"),
            {
                "full_name": "Alice Updated",
                "email": "alice@example.com",
                "location": "Bengaluru",
                "bio": "Updated bio",
                "avatar": _create_test_image("avatar.png"),
            },
        )
        self.assertRedirects(edit_resp, reverse("social:profile", args=["alice"]))
        self.alice.profile.refresh_from_db()
        self.assertEqual(self.alice.profile.full_name, "Alice Updated")
        self.assertEqual(self.alice.profile.location, "Bengaluru")
        self.assertTrue(bool(self.alice.profile.avatar))

    def test_invalid_avatar_file_rejected(self):
        self.client.force_login(self.alice)
        fake_file = SimpleUploadedFile("virus.txt", b"not an image", content_type="text/plain")
        resp = self.client.post(
            reverse("social:edit_profile"),
            {
                "full_name": "Alice Wonder",
                "email": "alice@example.com",
                "location": "Pune",
                "bio": "Hi",
                "avatar": fake_file,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("avatar", resp.context["form"].errors)


class PostAndCommentTests(ConnectlyBaseTestCase):
    def test_create_edit_delete_own_post(self):
        self.client.force_login(self.alice)
        create_resp = self.client.post(
            reverse("social:create_post"),
            {"caption": "Hello Connectly!", "image": _create_test_image()},
        )
        self.assertRedirects(create_resp, reverse("social:home"))
        post = Post.objects.get(author=self.alice)
        self.assertEqual(post.caption, "Hello Connectly!")
        self.assertTrue(bool(post.image))

        # Edit own post
        edit_resp = self.client.post(
            reverse("social:edit_post", args=[post.pk]),
            {"caption": "Hello Connectly (Edited)!"},
        )
        self.assertRedirects(edit_resp, reverse("social:post_detail", args=[post.pk]))
        post.refresh_from_db()
        self.assertEqual(post.caption, "Hello Connectly (Edited)!")

        # Delete own post
        del_resp = self.client.post(reverse("social:delete_post", args=[post.pk]))
        self.assertRedirects(del_resp, reverse("social:home"))
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_empty_post_rejected(self):
        self.client.force_login(self.alice)
        resp = self.client.post(reverse("social:create_post"), {"caption": "   "})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Post.objects.exists())

    def test_cannot_edit_or_delete_other_users_post(self):
        post = Post.objects.create(author=self.bob, caption="Bob's post")
        self.client.force_login(self.alice)

        self.assertEqual(self.client.get(reverse("social:edit_post", args=[post.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("social:edit_post", args=[post.pk]), {"caption": "Hacked"}).status_code, 403)
        self.client.post(reverse("social:delete_post", args=[post.pk]))
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())

    def test_add_and_delete_comment_with_permissions(self):
        post = Post.objects.create(author=self.bob, caption="Nice day!")
        self.client.force_login(self.alice)

        # AJAX add comment
        add_resp = self.client.post(
            reverse("social:add_comment", args=[post.pk]),
            {"content": "Totally agree!"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(add_resp.status_code, 200)
        data = add_resp.json()
        self.assertEqual(data["comments_count"], 1)
        comment = Comment.objects.get(pk=data["comment_id"])

        # Bob cannot delete Alice's comment
        self.client.force_login(self.bob)
        self.client.post(reverse("social:delete_comment", args=[comment.pk]))
        self.assertTrue(Comment.objects.filter(pk=comment.pk).exists())

        # Alice CAN delete her own comment
        self.client.force_login(self.alice)
        del_resp = self.client.post(
            reverse("social:delete_comment", args=[comment.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(del_resp.status_code, 200)
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())


class LikeFollowAndSearchTests(ConnectlyBaseTestCase):
    def test_toggle_like_and_unique_constraint(self):
        post = Post.objects.create(author=self.bob, caption="Like me!")
        self.client.force_login(self.alice)

        # Like
        r1 = self.client.post(reverse("social:toggle_like", args=[post.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(r1.json()["is_liked"])
        self.assertEqual(r1.json()["likes_count"], 1)

        # Duplicate blocked at DB level (atomic savepoint preserves outer test tx)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(user=self.alice, post=post)

        # Unlike
        r2 = self.client.post(reverse("social:toggle_like", args=[post.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(r2.json()["is_liked"])
        self.assertEqual(r2.json()["likes_count"], 0)

    def test_toggle_follow_and_prevent_self_follow(self):
        self.client.force_login(self.alice)

        # Self-follow blocked via view
        self_resp = self.client.post(reverse("social:toggle_follow", args=["alice"]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(self_resp.status_code, 400)

        # Self-follow blocked via model clean
        with self.assertRaises(ValidationError):
            Follow(follower=self.alice, following=self.alice).clean()

        # Follow Bob
        r1 = self.client.post(reverse("social:toggle_follow", args=["bob"]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(r1.json()["is_following"])
        self.assertEqual(r1.json()["followers_count"], 1)

        # Followers/Following lists render correctly
        self.assertContains(self.client.get(reverse("social:followers_list", args=["bob"])), "alice")
        self.assertContains(self.client.get(reverse("social:following_list", args=["alice"])), "bob")

        # Unfollow Bob
        r2 = self.client.post(reverse("social:toggle_follow", args=["bob"]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(r2.json()["is_following"])
        self.assertEqual(r2.json()["followers_count"], 0)

    def test_search_and_explore_and_following_tab(self):
        Post.objects.create(author=self.bob, caption="Exploring Django migrations today")
        self.client.force_login(self.alice)

        search_resp = self.client.get(reverse("social:search"), {"q": "Django"})
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, "Bob Builder")
        self.assertContains(search_resp, "Exploring Django migrations today")

        explore_resp = self.client.get(reverse("social:explore"))
        self.assertEqual(explore_resp.status_code, 200)

        # Following tab should NOT show Bob's post before following
        home_following = self.client.get(reverse("social:home"), {"tab": "following"})
        self.assertNotContains(home_following, "Exploring Django migrations today")

        Follow.objects.create(follower=self.alice, following=self.bob)
        home_following_after = self.client.get(reverse("social:home"), {"tab": "following"})
        self.assertContains(home_following_after, "Exploring Django migrations today")
