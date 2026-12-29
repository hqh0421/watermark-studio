"""静态图片水印处理器：jpg/jpeg/png/bmp/webp/tiff/heic 通吃。规格：docs/08-格式扩展方案.md §2.1/§3.1。

- Pillow 渲染（零新增依赖；heic 需 pillow-heif，模块顶部幂等注册）
- EXIF 方向先摆正；CMYK 先转 RGB；JPEG 铺白底（无透明通道）
- 超大图降采样处理防内存爆（>6000px 边长按比例缩到 6000 内处理再放大回原尺寸合成）
"""

from pathlib import Path

from PIL import Image, ImageOps

from ..models import WatermarkOptions
from ..renderer import render_layer
from .engine_errors import WatermarkError

_MAX_EDGE = 6000

try:  # heic 支持（可选依赖，未装则 .heic 落 unsupported）
    from pillow_heif import register_heif_opener
    register_heif_opener()
    _HEIC_OK = True
except ImportError:
    _HEIC_OK = False

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff", ".tif") + ((".heic", ".heif") if _HEIC_OK else ())


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    if src.suffix.lower() in (".heic", ".heif") and not _HEIC_OK:
        raise WatermarkError("unsupported", "heic 需要安装 pillow-heif")
    try:
        img = Image.open(str(src))
        img.load()
    except Exception as e:
        raise WatermarkError("corrupt", f"图片读取失败：{e}") from e

    img = ImageOps.exif_transpose(img)  # EXIF 方向摆正
    if img.mode == "CMYK":
        img = img.convert("RGB")

    scale = 1.0
    if max(img.size) > _MAX_EDGE:  # 超大图降采样处理，合成后放大回去
        scale = _MAX_EDGE / max(img.size)
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)

    base = img.convert("RGBA")
    layer = render_layer(base.width, base.height, options.style)
    out = Image.alpha_composite(base, layer)

    target_format = _save_format(dst)
    if target_format == "JPEG":
        out = out.convert("RGB")  # JPEG 无透明通道，合成时白底已由底图承担
    save_kwargs = {"quality": 92} if target_format in ("JPEG", "WEBP") else {}

    if scale < 1.0:  # 还原原始分辨率
        out = out.resize((round(out.width / scale), round(out.height / scale)), Image.LANCZOS)
    try:
        out.save(str(dst), format=target_format, **save_kwargs)
    except Exception as e:
        raise WatermarkError("corrupt", f"图片保存失败：{e}") from e
    return "renderer"


def _save_format(dst: Path) -> str:
    ext = dst.suffix.lower()
    return {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".bmp": "BMP",
            ".webp": "WEBP", ".tiff": "TIFF", ".tif": "TIFF",
            ".heic": "HEIF", ".heif": "HEIF"}.get(ext, "PNG")
