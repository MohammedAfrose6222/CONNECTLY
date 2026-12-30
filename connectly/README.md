# Connectly — Full Stack Social Media Platform

**Connectly** is a complete, responsive, mini social media web application built with **Python**, **Django 5**, **SQLite**, **HTML5**, **CSS3**, and **Vanilla JavaScript** — designed as a beginner-friendly project for the **CodeAlpha Full Stack Development Internship**.

---

## Features

- **User Authentication**
  - Register, log in, and log out safely using Django session-based authentication
  - Secure PBKDF2 password hashing (passwords are never stored as plain text)
  - Strong form validation for usernames, emails, and passwords
  - CSRF protection on every form and AJAX request
- **User Profiles**
  - Profile picture upload (with live preview and image type/size validation)
  - Full name, `@username`, bio, location, and join date
  - Edit profile option (including removing or replacing profile photo)
  - Followers, Following, and Posts counters
  - Feed / Grid toggle for viewing a user's published posts
- **Posts & Comments**
  - Create posts with captions, images, or both (inline quick composer + dedicated page)
  - View posts in the Home feed (`All Posts` & `Following` tabs) and Explore page
  - Edit and delete your own posts (server-side ownership enforcement returns `403` otherwise)
  - View, add (with instant AJAX), and delete your own comments
- **Like & Follow System**
  - Like and unlike posts with animated heart feedback and live count updates
  - Follow and unfollow other users across Feed, Explore, Search, Profile, and Sidebar
  - View full Followers and Following lists
  - Database-level `UniqueConstraint` and `CheckConstraint` prevent duplicate likes, duplicate follows, and self-follows
- **Search & Discovery**
  - Search users by username, full name, bio, or location
  - Search posts by caption or author username
  - Explore trending posts and featured creators
- **Responsive Modern UI**
  - Clean white and deep dark-blue (`#0F294A`) visual theme with subtle blue accents
  - Desktop left sidebar + centered feed + right discovery rail
  - Responsive tablet & mobile layout with sticky mobile header and bottom navigation bar
  - Custom confirmation modals and auto-dismissing toast notifications

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Backend | Python 3.13, Django 5.2 |
| Image Handling | Pillow |
| Database | SQLite3 |

---

## Project Structure

```text
connectly/
├── manage.py
├── requirements.txt
├── README.md
├── .gitignore
├── config/                    # Django project settings & root routing
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── social/                    # Main social media Django app
│   ├── migrations/            # Database migrations
│   ├── management/commands/
│   │   └── seed_connectly.py  # Demo data & sample image generator
│   ├── admin.py               # Django Admin registration
│   ├── apps.py                # App config & signal loader
│   ├── context_processors.py  # Right-rail suggested users
│   ├── forms.py               # Auth, profile, post & comment forms
│   ├── models.py              # Profile, Post, Comment, Like, Follow models
│   ├── signals.py             # Auto-create Profile when User registers
│   ├── tests.py               # Automated unit & integration tests
│   ├── urls.py                # App URL routes
│   ├── validators.py          # Image size, extension & binary validation
│   └── views.py               # All page & AJAX endpoints
├── templates/
│   ├── base.html
│   └── social/
│       ├── home.html
│       ├── explore.html
│       ├── login.html
│       ├── register.html
│       ├── profile.html
│       ├── edit_profile.html
│       ├── post_form.html
│       ├── post_detail.html
│       ├── follow_list.html
│       ├── search_results.html
│       ├── error.html
│       └── includes/
│           ├── sidebar.html
│           ├── mobile_header.html
│           ├── mobile_nav.html
│           ├── post_card.html
│           ├── comment_item.html
│           └── user_card.html
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── images/
│       ├── logo.svg
│       └── default-avatar.svg
└── media/                     # User uploaded files
    ├── profiles/
    └── posts/
```

---

## Installation & Running Locally

### 1. Open the project folder

```bash
cd connectly
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Apply database migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### 5. (Optional) Load demo users, posts & sample images

```bash
python manage.py seed_connectly
```

Demo account created by the seed command:
- **Username:** `aarav.sharma`
- **Password:** `Connectly@2026`

*(Other demo accounts: `maya.patel`, `rohan.verma`, `ananya.rao` — same password.)*

### 6. (Optional) Create an Admin superuser

```bash
python manage.py createsuperuser
```

Then visit `http://127.0.0.1:8000/admin/` to manage models in Django Admin.

### 7. Start the development server

```bash
python manage.py runserver
```

Open your browser and go to: **http://127.0.0.1:8000/**

---

## Running Automated Tests

Connectly includes tests covering authentication, password hashing, profile editing, image validation, post ownership protection, comments, duplicate-like/follow constraints, self-follow prevention, search, explore, and feed filtering:

```bash
python manage.py test social --verbosity=2
```

---

## Database Models Overview

1. **Profile** (`OneToOneField` → `User`) — `full_name`, `bio`, `location`, `avatar`, timestamps
2. **Post** (`ForeignKey` → `User`) — `caption`, `image`, `created_at`, `updated_at`
3. **Comment** (`ForeignKey` → `Post`, `ForeignKey` → `User`) — `content`, timestamps
4. **Like** (`ForeignKey` → `User`, `ForeignKey` → `Post`) — unique constraint `(user, post)`
5. **Follow** (`ForeignKey` → `User` follower, `ForeignKey` → `User` following) — unique constraint `(follower, following)` + check constraint preventing self-follow

---

## Security & Validation

- Django's built-in PBKDF2 password hashing (`check_password` / `set_password`)
- `{% csrf_token %}` on every POST form and `X-CSRFToken` header on every `fetch()` call
- `@login_required` protects all social pages
- POST-only logout, delete, like, follow, and comment mutations (`@require_POST`)
- Strict ownership checks on edit/delete post and delete comment views
- Uploaded image validation via Pillow (`img.verify()`), file extension whitelist (`.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`), and 5 MB max size limit
- Safe `next` redirect checking via `url_has_allowed_host_and_scheme`

---

## How to Upload Connectly to GitHub

1. Create a new empty repository on [GitHub](https://github.com/new) named `connectly` (do **not** initialize with a README).
2. Inside the `connectly/` directory, initialize Git and commit your code:

```bash
git init
git add .
git commit -m "Initial commit: Connectly full-stack Django social media platform"
```

3. Rename the default branch to `main`, connect your GitHub remote, and push:

```bash
git branch -M main
git remote add origin https://github.com/<your-username>/connectly.git
git push -u origin main
```

*(Note: `.gitignore` already excludes `.venv/`, `db.sqlite3`, `__pycache__/`, and user-uploaded media files so your repository stays clean and lightweight.)*
