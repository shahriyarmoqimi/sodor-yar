from __future__ import annotations

import base64
import io
import time

from PIL import Image, ImageOps

from app.config import settings


def preprocess_image(image_bytes: bytes) -> tuple[str, float]:
    """Normalize orientation, resize to max width, JPEG-encode, and return (base64, ms)."""
    start = time.perf_counter()

    with Image.open(io.BytesIO(image_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode != "RGB":
            img = img.convert("RGB")

        max_w = settings.max_image_width
        if img.width > max_w:
            ratio = max_w / float(img.width)
            new_h = max(1, int(img.height * ratio))
            img = img.resize((max_w, new_h), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=settings.jpeg_quality, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return b64, elapsed_ms


def preprocess_card_pair(front_bytes: bytes, back_bytes: bytes) -> tuple[str, str, float]:
    """Preprocess front and back card images and return (front_b64, back_b64, total_ms)."""
    front_b64, ms_front = preprocess_image(front_bytes)
    back_b64, ms_back = preprocess_image(back_bytes)
    return front_b64, back_b64, round(ms_front + ms_back, 2)
