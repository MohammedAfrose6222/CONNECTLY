"""
Management command to populate Connectly with realistic demo accounts,
generated sample images (via Pillow), posts, comments, likes, and follows.

Usage:
    python manage.py seed_connectly
"""
import io
import math
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont

from social.models import Comment, Follow, Like, Post


def _make_avatar(initials, bg_color, accent_color):
    """Create a crisp circular-friendly 320x320 avatar PNG."""
    size = 320
    img = Image.new("RGB", (size, size), bg_color)
    draw = ImageDraw.Draw(img)

    # Subtle diagonal accent circle
    draw.ellipse((-40, 170, 260, 470), fill=accent_color)
    draw.ellipse((180, -60, 380, 140), fill=accent_color)

    # Draw crisp centered initials
    try:
        font = ImageFont.truetype("arialbd.ttf", 112)
    except OSError:
        try:
            font = ImageFont.truetype("arial.ttf", 112)
        except OSError:
            font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), initials, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) / 2, (size - th) / 2 - 10), initials, fill="#FFFFFF", font=font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return ContentFile(buf.getvalue())


def _make_post_image(theme, title, subtitle):
    """Create a clean, editorial 1200x800 illustration image using Pillow."""
    w, h = 1200, 800
    palettes = {
        "navy": ((15, 41, 74), (37, 99, 235), (147, 197, 253)),
        "teal": ((13, 59, 76), (20, 184, 166), (153, 246, 228)),
        "slate": ((30, 41, 59), (99, 102, 241), (199, 210, 254)),
        "sunset": ((49, 46, 129), (236, 72, 153), (253, 186, 116)),
        "emerald": ((6, 78, 59), (16, 185, 129), (167, 243, 208)),
    }
    c1, c2, c3 = palettes.get(theme, palettes["navy"])

    img = Image.new("RGB", (w, h), c1)
    draw = ImageDraw.Draw(img)

    # Smooth vertical/diagonal gradient background
    for y in range(h):
        t = y / h
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Decorative geometric waves / circles
    for i in range(6):
        rad = 120 + i * 58
        cx = 940 - i * 25
        cy = 220 + i * 18
        outline_col = (
            min(255, int(c3[0] * 0.7 + c2[0] * 0.3)),
            min(255, int(c3[1] * 0.7 + c2[1] * 0.3)),
            min(255, int(c3[2] * 0.7 + c2[2] * 0.3)),
        )
        draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=outline_col, width=3)

    # Subtle bottom wave
    points = []
    for x in range(0, w + 20, 20):
        y = 610 + int(32 * math.sin(x / 140.0))
        points.append((x, y))
    points.extend([(w, h), (0, h)])
    draw.polygon(points, fill=(c1[0], c1[1], c1[2]))

    # Subtle card badge and typography
    try:
        title_font = ImageFont.truetype("arialbd.ttf", 58)
        sub_font = ImageFont.truetype("arial.ttf", 30)
        tag_font = ImageFont.truetype("arialbd.ttf", 20)
    except OSError:
        title_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()
        tag_font = ImageFont.load_default()

    # Pill tag
    draw.rounded_rectangle((84, 155, 268, 199), radius=22, fill=(255, 255, 255))
    draw.text((112, 165), "CONNECTLY", fill=c1, font=tag_font)

    # Main text (multiline spacing avoids any overlap with subtitle)
    draw.multiline_text((84, 238), title, fill="#FFFFFF", font=title_font, spacing=14)
    draw.text((84, 412), subtitle, fill=c3, font=sub_font)

    # Accent divider
    draw.rounded_rectangle((84, 476, 220, 484), radius=4, fill=c3)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return ContentFile(buf.getvalue())


class Command(BaseCommand):
    help = "Seed Connectly with sample users, posts, comments, likes, and follows."

    def handle(self, *args, **options):
        demo_users = [
            {
                "username": "aarav.sharma",
                "full_name": "Aarav Sharma",
                "email": "aarav@connectly.local",
                "location": "Bengaluru, India",
                "bio": "Full-stack developer learning Django, building clean web apps, and sharing code notes.",
                "initials": "AS",
                "bg": (15, 41, 74),
                "accent": (37, 99, 235),
            },
            {
                "username": "maya.patel",
                "full_name": "Maya Patel",
                "email": "maya@connectly.local",
                "location": "Mumbai, India",
                "bio": "UI/UX designer obsessed with typography, minimalist interfaces, and morning coffee.",
                "initials": "MP",
                "bg": (13, 74, 92),
                "accent": (20, 184, 166),
            },
            {
                "username": "rohan.verma",
                "full_name": "Rohan Verma",
                "email": "rohan@connectly.local",
                "location": "Delhi, India",
                "bio": "Python enthusiast, tech blogger & weekend photographer exploring urban architecture.",
                "initials": "RV",
                "bg": (49, 46, 129),
                "accent": (99, 102, 241),
            },
            {
                "username": "ananya.rao",
                "full_name": "Ananya Rao",
                "email": "ananya@connectly.local",
                "location": "Hyderabad, India",
                "bio": "Computer science student documenting my internship journey and open-source projects.",
                "initials": "AR",
                "bg": (6, 78, 59),
                "accent": (16, 185, 129),
            },
        ]

        users = {}
        for data in demo_users:
            user, created = User.objects.get_or_create(
                username=data["username"],
                defaults={
                    "email": data["email"],
                    "first_name": data["full_name"].split()[0],
                    "last_name": data["full_name"].split()[-1],
                },
            )
            if created:
                user.set_password("Connectly@2026")
                user.save()
                self.stdout.write(self.style.SUCCESS(f"Created demo user @{user.username}"))

            profile = user.profile
            profile.full_name = data["full_name"]
            profile.bio = data["bio"]
            profile.location = data["location"]
            if not profile.avatar:
                profile.avatar.save(
                    f"{data['username']}.png",
                    _make_avatar(data["initials"], data["bg"], data["accent"]),
                    save=False,
                )
            profile.save()
            users[data["username"]] = user

        if Post.objects.exists():
            self.stdout.write(self.style.WARNING("Posts already exist — skipping sample post creation."))
            return

        posts_data = [
            {
                "author": "aarav.sharma",
                "caption": "Just shipped Connectly — my full-stack Django social media platform for the CodeAlpha Internship! Complete with authentication, profiles, image uploads, likes, comments, and follows. Drop your feedback below!",
                "image": ("navy", "Building Connectly\nwith Django 5", "Clean architecture, SQLite & Vanilla JS"),
            },
            {
                "author": "maya.patel",
                "caption": "Deep navy + crisp white is still one of the most timeless color palettes for modern web apps. Good contrast and generous whitespace make every interface feel effortless to read.",
                "image": ("teal", "Design Systems\nThat Breathe", "Typography, spacing & accessible contrast"),
            },
            {
                "author": "rohan.verma",
                "caption": "Quick Django tip for beginners: always use select_related() and prefetch_related() on your feed queries. It prevents the dreaded N+1 query problem and keeps page loads super snappy!",
                "image": ("slate", "Python & Django\nPerformance Tips", "Write cleaner queries from day one"),
            },
            {
                "author": "ananya.rao",
                "caption": "Week 3 of my Full Stack internship complete! It feels amazing seeing database models, migrations, CSRF protection, and responsive CSS all come together in one working project.",
                "image": ("emerald", "Internship Milestone\nUnlocked", "Learning full-stack engineering step by step"),
            },
            {
                "author": "maya.patel",
                "caption": "What's one feature every beginner should build to level up their backend skills? For me, it's definitely a like/follow system with proper unique constraints in the database.",
                "image": None,
            },
        ]

        created_posts = []
        for idx, pdata in enumerate(posts_data):
            post = Post(author=users[pdata["author"]], caption=pdata["caption"])
            if pdata["image"]:
                theme, title, subtitle = pdata["image"]
                post.image.save(
                    f"sample_{idx + 1}.png",
                    _make_post_image(theme, title, subtitle),
                    save=False,
                )
            post.save()
            created_posts.append(post)

        # Follow graph
        follows = [
            ("aarav.sharma", "maya.patel"),
            ("aarav.sharma", "rohan.verma"),
            ("aarav.sharma", "ananya.rao"),
            ("maya.patel", "aarav.sharma"),
            ("maya.patel", "ananya.rao"),
            ("rohan.verma", "aarav.sharma"),
            ("rohan.verma", "maya.patel"),
            ("ananya.rao", "aarav.sharma"),
            ("ananya.rao", "maya.patel"),
            ("ananya.rao", "rohan.verma"),
        ]
        for f1, f2 in follows:
            Follow.objects.get_or_create(follower=users[f1], following=users[f2])

        # Likes
        likes_map = [
            (0, ["maya.patel", "rohan.verma", "ananya.rao"]),
            (1, ["aarav.sharma", "rohan.verma", "ananya.rao"]),
            (2, ["aarav.sharma", "maya.patel"]),
            (3, ["aarav.sharma", "maya.patel", "rohan.verma"]),
            (4, ["aarav.sharma", "ananya.rao"]),
        ]
        for post_idx, likers in likes_map:
            for uname in likers:
                Like.objects.get_or_create(user=users[uname], post=created_posts[post_idx])

        # Comments
        comments_data = [
            (0, "maya.patel", "The layout looks super crisp! Love the dark blue & white palette."),
            (0, "rohan.verma", "Awesome work Aarav! Adding unique constraints on Like and Follow is great practice."),
            (1, "aarav.sharma", "Completely agree! Generous padding instantly upgrades the UI."),
            (2, "ananya.rao", "Bookmarked this tip — definitely going to use prefetch_related in my next project."),
            (3, "maya.patel", "Congrats on the milestone Ananya! Keep building."),
        ]
        for post_idx, uname, text in comments_data:
            Comment.objects.create(post=created_posts[post_idx], author=users[uname], content=text)

        self.stdout.write(
            self.style.SUCCESS(
                "Seed complete! Demo login -> username: aarav.sharma | password: Connectly@2026"
            )
        )
