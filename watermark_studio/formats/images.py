"""Static image watermarking with original display resolution retained."""
from pathlib import Path

from PIL import Image, ImageOps

from ..models import WatermarkOptions
from ..renderer import render_layer
from .engine_errors import WatermarkError

_MAX_EDGE = 6000
_MAX_PIXELS = 64_000_000

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    _HEIC_OK = True
except ImportError:
    _HEIC_OK = False

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff", ".tif") + ((".heic", ".heif") if _HEIC_OK else ())


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    if src.suffix.lower() in (".heic", ".heif") and not _HEIC_OK:
        raise WatermarkError("unsupported", "HEIC requires pillow-heif")
    try:
        with Image.open(str(src)) as opened:
            if opened.width * opened.height > _MAX_PIXELS:
                raise WatermarkError("image_too_large", "Image exceeds 64 megapixels")
            if getattr(opened, "n_frames", 1) != 1:
                raise WatermarkError("multi_frame", "Multi-frame static image is not modified")
            opened.load()
            img = ImageOps.exif_transpose(opened)
            icc_profile = img.info.get("icc_profile") if img.mode in {"RGB", "RGBA"} else None
            base = img.convert("RGBA")
    except WatermarkError:
        raise
    except Exception as e:
        raise WatermarkError("corrupt", "Image cannot be read") from e

    # Scale only the watermark layer; never resize and re-enlarge the source pixels.
    scale = min(1.0, _MAX_EDGE / max(base.size))
    layer = render_layer(max(1, round(base.width * scale)),
                         max(1, round(base.height * scale)), options.style)
    if layer.size != base.size:
        layer = layer.resize(base.size, Image.LANCZOS)
    out = Image.alpha_composite(base, layer)
    target_format = _save_format(dst)
    if target_format == "JPEG":
        background = Image.new("RGBA", out.size, "white")
        out = Image.alpha_composite(background, out).convert("RGB")
    save_kwargs = {"quality": 92} if target_format in ("JPEG", "WEBP") else {}
    if icc_profile and target_format in ("JPEG", "PNG", "TIFF", "WEBP"):
        save_kwargs["icc_profile"] = icc_profile
    try:
        out.save(str(dst), format=target_format, **save_kwargs)
    except Exception as e:
        raise WatermarkError("corrupt", "Image cannot be written") from e
    return "renderer"


def _save_format(dst: Path) -> str:
    ext = dst.suffix.lower()
    return {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".bmp": "BMP",
            ".webp": "WEBP", ".tiff": "TIFF", ".tif": "TIFF",
            ".heic": "HEIF", ".heif": "HEIF"}.get(ext, "PNG")
