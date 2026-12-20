import base64
import io

from PIL import Image

from app.config import settings
from app.core.preprocessor import preprocess_image


def _make_image_bytes(size: tuple[int, int], mode: str = "RGB", fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size, color=(120, 180, 220)).save(buf, format=fmt)
    return buf.getvalue()


def test_preprocess_downscales_large_rgba_to_rgb_jpeg():
    raw = _make_image_bytes((1680, 1000), mode="RGBA", fmt="PNG")
    b64, elapsed_ms = preprocess_image(raw)

    assert elapsed_ms >= 0
    decoded = Image.open(io.BytesIO(base64.b64decode(b64)))
    assert decoded.format == "JPEG"
    assert decoded.mode == "RGB"
    assert decoded.width == settings.max_image_width
    assert decoded.height == 500


def test_preprocess_does_not_upscale_small_image():
    raw = _make_image_bytes((400, 300), mode="RGB", fmt="JPEG")
    b64, _ = preprocess_image(raw)

    decoded = Image.open(io.BytesIO(base64.b64decode(b64)))
    assert decoded.size == (400, 300)
