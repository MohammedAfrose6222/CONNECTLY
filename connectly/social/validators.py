"""
Custom validators for user-uploaded images in Connectly.
"""
import io
import os
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}


def validate_image_file(file_obj):
    """
    Validate image extension, file size, and actual binary image content.
    Protects against disguised malicious files or oversized uploads.
    """
    if not file_obj:
        return

    # 1. File size validation
    max_mb = getattr(settings, "MAX_UPLOAD_IMAGE_SIZE_MB", 5)
    max_bytes = max_mb * 1024 * 1024
    if file_obj.size > max_bytes:
        raise ValidationError(
            f"Image file is too large. Maximum allowed size is {max_mb} MB."
        )

    # 2. Extension validation
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        allowed = ", ".join(sorted(e.lstrip(".").upper() for e in ALLOWED_IMAGE_EXTENSIONS))
        raise ValidationError(
            f"Unsupported image format ({ext or 'unknown'}). Allowed formats: {allowed}."
        )

    # 3. Actual image content verification using Pillow on an in-memory copy
    # (prevents Pillow from leaving file handles locked on Windows).
    try:
        position = file_obj.tell()
    except (AttributeError, OSError):
        position = 0

    try:
        file_obj.seek(0)
        raw_bytes = file_obj.read()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
            if img.format not in ALLOWED_IMAGE_FORMATS:
                raise ValidationError(
                    "Invalid image file. Please upload a valid JPG, PNG, WEBP, or GIF image."
                )
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValidationError(
            "The uploaded file is corrupted or is not a valid image."
        )
    finally:
        try:
            file_obj.seek(position)
        except (AttributeError, OSError):
            pass
