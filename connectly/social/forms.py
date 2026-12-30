"""
Forms and input validation for Connectly.
"""
import re
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Comment, Post, Profile


class RegisterForm(UserCreationForm):
    """Custom registration form with full name, email, and strict validation."""

    full_name = forms.CharField(
        max_length=120,
        required=True,
        label="Full Name",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your full name",
                "autocomplete": "name",
            }
        ),
    )
    username = forms.CharField(
        max_length=30,
        required=True,
        label="Username",
        help_text="3-30 characters. Letters, numbers, dots, and underscores only.",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Choose a username",
                "autocomplete": "username",
            }
        ),
    )
    email = forms.EmailField(
        required=True,
        label="Email Address",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "you@example.com",
                "autocomplete": "email",
            }
        ),
    )
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Create a strong password",
                "autocomplete": "new-password",
            }
        ),
    )
    password2 = forms.CharField(
        label="Confirm Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Re-enter your password",
                "autocomplete": "new-password",
            }
        ),
    )

    class Meta:
        model = User
        fields = ("full_name", "username", "email", "password1", "password2")

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip().lower()
        if len(username) < 3:
            raise forms.ValidationError("Username must be at least 3 characters long.")
        if not re.match(r"^[a-z0-9._]+$", username):
            raise forms.ValidationError(
                "Username may only contain letters, numbers, dots (.), and underscores (_)."
            )
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("That username is already taken. Please choose another.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_full_name(self):
        name = self.cleaned_data.get("full_name", "").strip()
        if len(name) < 2:
            raise forms.ValidationError("Please enter your full name (at least 2 characters).")
        return name

    def save(self, commit=True):
        user = super().save(commit=False)
        full_name = self.cleaned_data["full_name"].strip()
        parts = full_name.split(" ", 1)
        user.first_name = parts[0]
        user.last_name = parts[1] if len(parts) > 1 else ""
        user.email = self.cleaned_data["email"]
        user.username = self.cleaned_data["username"]
        if commit:
            user.save()
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.full_name = full_name
            profile.save()
        return user


class LoginForm(AuthenticationForm):
    """Styled login form using Django's built-in session authentication."""

    username = forms.CharField(
        label="Username",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your username",
                "autocomplete": "username",
                "autofocus": True,
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your password",
                "autocomplete": "current-password",
            }
        ),
    )


class ProfileEditForm(forms.ModelForm):
    """Allows a user to update their profile info and avatar."""

    email = forms.EmailField(
        required=True,
        label="Email Address",
        widget=forms.EmailInput(
            attrs={"class": "form-control", "placeholder": "you@example.com"}
        ),
    )
    remove_avatar = forms.BooleanField(
        required=False,
        label="Remove current profile picture",
    )

    class Meta:
        model = Profile
        fields = ("full_name", "bio", "location", "avatar")
        widgets = {
            "full_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Your full name"}
            ),
            "bio": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Tell people a little about yourself...",
                    "maxlength": 300,
                }
            ),
            "location": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "City, Country"}
            ),
            "avatar": forms.ClearableFileInput(
                attrs={"class": "file-input", "accept": "image/jpeg,image/png,image/webp,image/gif"}
            ),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields["email"].initial = self.user.email

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if self.user:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError("This email is already associated with another account.")
        return email

    def clean_full_name(self):
        return self.cleaned_data.get("full_name", "").strip()

    def clean_bio(self):
        return self.cleaned_data.get("bio", "").strip()

    def clean_location(self):
        return self.cleaned_data.get("location", "").strip()

    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.cleaned_data.get("remove_avatar") and not self.files.get("avatar"):
            if profile.avatar:
                profile.avatar.delete(save=False)
            profile.avatar = None
        if commit:
            profile.save()
            if self.user:
                self.user.email = self.cleaned_data["email"]
                parts = profile.full_name.split(" ", 1) if profile.full_name else [""]
                self.user.first_name = parts[0]
                self.user.last_name = parts[1] if len(parts) > 1 else ""
                self.user.save(update_fields=["email", "first_name", "last_name"])
        return profile


class PostForm(forms.ModelForm):
    """Form for creating and editing posts (caption and/or image)."""

    remove_image = forms.BooleanField(
        required=False,
        label="Remove current image",
    )

    class Meta:
        model = Post
        fields = ("caption", "image")
        widgets = {
            "caption": forms.Textarea(
                attrs={
                    "class": "form-control post-caption-input",
                    "rows": 4,
                    "placeholder": "Share something with your network...",
                    "maxlength": 2200,
                }
            ),
            "image": forms.FileInput(
                attrs={
                    "class": "file-input",
                    "accept": "image/jpeg,image/png,image/webp,image/gif",
                }
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        caption = (cleaned_data.get("caption") or "").strip()
        cleaned_data["caption"] = caption

        new_image = cleaned_data.get("image")
        remove_image = cleaned_data.get("remove_image")
        existing_image = self.instance.image if (self.instance and self.instance.pk) else None

        has_image = bool(new_image) or (bool(existing_image) and not remove_image)

        if not caption and not has_image:
            raise forms.ValidationError("Please write a caption or upload an image to publish your post.")

        return cleaned_data

    def save(self, commit=True):
        post = super().save(commit=False)
        if self.cleaned_data.get("remove_image") and not self.files.get("image"):
            if post.image:
                post.image.delete(save=False)
            post.image = None
        if commit:
            post.save()
        return post


class CommentForm(forms.ModelForm):
    """Form for adding a comment to a post."""

    class Meta:
        model = Comment
        fields = ("content",)
        widgets = {
            "content": forms.TextInput(
                attrs={
                    "class": "comment-input",
                    "placeholder": "Write a comment...",
                    "maxlength": 600,
                    "autocomplete": "off",
                }
            ),
        }

    def clean_content(self):
        content = (self.cleaned_data.get("content") or "").strip()
        if not content:
            raise forms.ValidationError("Comment cannot be empty.")
        return content
