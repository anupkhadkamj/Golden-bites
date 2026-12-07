"""Image WebP optimization, safe URL parsing, and helper utilities."""

from __future__ import annotations

import io
import os
import re
import secrets
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.utils import timezone
from PIL import Image, ImageOps

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".webm"}
MAX_VIDEO_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB


def validate_video_file(file_obj) -> None:
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValidationError("Please upload an MP4 or WebM video file.")
    if getattr(file_obj, "size", 0) > MAX_VIDEO_SIZE_BYTES:
        raise ValidationError("Video file size must be 50 MB or smaller.")


def optimize_image_to_webp(
    image_field,
    *,
    max_width: int = 1600,
    quality: int = 84,
) -> None:
    """
    Convert an uploaded ImageField value to an optimized WebP image in-place
    before saving the model instance. Skips files that are already WebP and
    not newly uploaded in memory.
    """
    if not image_field or not getattr(image_field, "file", None):
        return

    # Only process newly uploaded files or non-WebP files
    current_name = getattr(image_field, "name", "") or ""
    is_committed = getattr(image_field, "_committed", True)
    if is_committed and current_name.lower().endswith(".webp"):
        return

    try:
        image_field.file.seek(0)
        with Image.open(image_field.file) as img:
            img = ImageOps.exif_transpose(img)
            has_alpha = img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            )
            target_mode = "RGBA" if has_alpha else "RGB"
            if img.mode != target_mode:
                img = img.convert(target_mode)

            if img.width > max_width:
                ratio = max_width / float(img.width)
                new_height = max(1, int(round(img.height * ratio)))
                img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

            output = io.BytesIO()
            img.save(output, format="WEBP", quality=quality, method=6)
            output.seek(0)

            base_name = os.path.splitext(os.path.basename(current_name or "image"))[0]
            # Keep filename clean and filesystem-safe
            safe_base = re.sub(r"[^a-zA-Z0-9_-]+", "-", base_name).strip("-") or "image"
            new_filename = f"{safe_base}.webp"
            old_name = current_name
            storage = image_field.storage
            image_field.save(new_filename, ContentFile(output.read()), save=False)
            if (
                old_name
                and old_name != image_field.name
                and not old_name.lower().endswith(".webp")
                and storage.exists(old_name)
            ):
                storage.delete(old_name)
    except Exception:
        # Leave original file intact if Pillow cannot parse (e.g., SVG or mock in tests)
        return


def parse_video_embed_url(raw_url: str) -> str:
    """
    Convert a standard YouTube or Vimeo watch/share URL into a clean,
    privacy-enhanced iframe embed URL. Returns empty string if invalid/unsupported.
    """
    if not raw_url:
        return ""

    url = raw_url.strip()
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower().lstrip("www.")

    # YouTube
    if host in {"youtube.com", "m.youtube.com", "youtube-nocookie.com"}:
        path = parsed.path.strip("/")
        video_id = ""
        if path == "watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif path.startswith("embed/"):
            video_id = path.split("/", 1)[1].split("/")[0]
        elif path.startswith("shorts/"):
            video_id = path.split("/", 1)[1].split("/")[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
            return f"https://www.youtube-nocookie.com/embed/{video_id}?rel=0"
        return ""

    if host == "youtu.be":
        video_id = parsed.path.strip("/").split("/")[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
            return f"https://www.youtube-nocookie.com/embed/{video_id}?rel=0"
        return ""

    # Vimeo
    if host in {"vimeo.com", "player.vimeo.com"}:
        match = re.search(r"(\d{6,15})", parsed.path)
        if match:
            return f"https://player.vimeo.com/video/{match.group(1)}?dnt=1"
        return ""

    # TikTok
    if host in {"tiktok.com", "m.tiktok.com"}:
        match = re.search(r"/video/(\d{10,25})", parsed.path)
        if match:
            return f"https://www.tiktok.com/embed/v2/{match.group(1)}"
        return ""

    return ""


def extract_google_maps_embed_src(raw_value: str) -> str:
    """
    Accept either a Google Maps <iframe> snippet or a direct Google Maps embed URL
    and return a validated HTTPS Google Maps embed URL.
    """
    if not raw_value:
        return ""

    text = raw_value.strip()
    iframe_match = re.search(r'src=["\']([^"\']+)["\']', text, flags=re.IGNORECASE)
    candidate = iframe_match.group(1).strip() if iframe_match else text

    parsed = urlparse(candidate)
    if parsed.scheme != "https":
        return ""

    host = (parsed.netloc or "").lower()
    allowed_hosts = {"www.google.com", "google.com", "maps.google.com"}
    if host not in allowed_hosts:
        return ""

    if not (
        parsed.path.startswith("/maps/embed")
        or (host == "maps.google.com" and "output=embed" in parsed.query)
        or (parsed.path == "/maps" and "output=embed" in parsed.query)
    ):
        return ""

    return candidate


def generate_reservation_code() -> str:
    today = timezone.localdate().strftime("%y%m%d")
    token = secrets.token_hex(2).upper()
    return f"GB-{today}-{token}"


def generate_order_code() -> str:
    today = timezone.localdate().strftime("%y%m%d")
    token = secrets.token_hex(2).upper()
    return f"GBO-{today}-{token}"


def generate_bill_code() -> str:
    today = timezone.localdate().strftime("%y%m%d")
    token = secrets.token_hex(2).upper()
    return f"GBB-{today}-{token}"


def validate_pdf_file(file_obj) -> None:
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext != ".pdf":
        raise ValidationError("Please upload a valid PDF (.pdf) document.")
    if getattr(file_obj, "size", 0) > 15 * 1024 * 1024:
        raise ValidationError("PDF file size must be 15 MB or smaller.")


def format_nepali_currency(amount) -> str:
    """Format a Decimal/numeric price in Nepali Rupees using Nepali comma grouping (e.g. रु. 1,250)."""
    if amount is None:
        return ""
    value = float(amount)
    is_whole = value == int(value)
    whole = int(value)
    s = str(abs(whole))
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted_int = ",".join(reversed(groups)) + "," + last3
    else:
        formatted_int = s
    sign = "-" if value < 0 else ""
    if is_whole:
        return f"रु. {sign}{formatted_int}"
    decimals = f"{abs(value) - abs(whole):.2f}"[1:]
    return f"रु. {sign}{formatted_int}{decimals}"
