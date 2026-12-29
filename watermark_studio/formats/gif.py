"""GIF 动图水印处理器：逐帧合成水印层。规格：docs/08-格式扩展方案.md §3.2。

- 每帧 alpha_composite 水印层（同一图层，视觉一致）
- 保留帧时长/循环；调色板帧先转 RGBA 处理
- 帧数上限 500 防卡死（超出报 corrupt 提示转 mp4 场景）
"""

from pathlib import Path

from PIL import Image, ImageSequence

from ..models import WatermarkOptions
from ..renderer import render_layer
from .engine_errors import WatermarkError

_MAX_FRAMES = 500


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    try:
        im = Image.open(str(src))
    except Exception as e:
        raise WatermarkError("corrupt", f"GIF 读取失败：{e}") from e

    frames = []
    durations = []
    for i, frame in enumerate(ImageSequence.Iterator(im)):
        if i >= _MAX_FRAMES:
            raise WatermarkError("corrupt", f"GIF 帧数超过上限 {_MAX_FRAMES}")
        base = frame.convert("RGBA")
        frames.append(Image.alpha_composite(base, render_layer(base.width, base.height, options.style)))
        durations.append(frame.info.get("duration", 100))

    first, rest = frames[0], frames[1:]
    first.save(str(dst), format="GIF", save_all=True, append_images=rest,
               duration=durations, loop=im.info.get("loop", 0), disposal=2)
    return "renderer"
