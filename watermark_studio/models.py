"""数据模型。规格：docs/03-核心引擎设计.md §1（字段与 server/app/schemas.py 的 pydantic 模型一一对应）。"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Layout(str, Enum):
    TILE = "tile"        # 平铺（默认，防截图）
    CENTER = "center"    # 页面居中单个
    BOTTOM = "bottom"    # 底部单个（页脚式）


@dataclass
class TextStyle:
    content: str = "内部资料 禁止外传"
    font_size: int = 36            # pt
    color: str = "#808080"         # hex
    opacity: float = 0.15          # 0~1，越小越淡
    rotation: int = 45             # 顺时针角度（xlsx 不支持，引擎/前端需禁用）
    layout: Layout = Layout.TILE


@dataclass
class WatermarkOptions:
    style: TextStyle = field(default_factory=TextStyle)
    name_template: str = "{name}-水印{ext}"
    output_dir: Path | None = None        # None → 源目录/watermarked/
    overwrite: bool = False               # True 允许覆盖输出，但永不覆盖源文件
    max_workers: int = 4
    progress_callback: object | None = None  # callable(done:int, total:int)，GUI/前端进度用


@dataclass
class TaskResult:
    input: Path
    output: Path | None = None
    success: bool = False
    error: str | None = None      # 短码：not_found / unsupported / encrypted / 异常摘要
    elapsed_ms: int = 0
    font_used: str | None = None  # 排查中文乱码用
