"""Excel (xlsx) 水印处理器：全页透明水印图层覆盖工作表。规格：docs/03-核心引擎设计.md §5.3。

> 2026-11-20 二次迭代：页眉文本法被用户否决（横排贴顶、不穿内容、普通视图不可见），
> 改用共享渲染器渲染全页斜排透明 PNG，锚定 A1 覆盖已用区域——
> 屏幕可见、打印/导出 PDF 可见、斜穿内容，与其他格式视觉一致。

实现：
1. 估算每张工作表已用区域的像素尺寸（列宽字符数→px、行高点→px）
2. renderer.render_layer 以 2x 分辨率渲染斜排半透明水印图层
3. openpyxl add_image 锚定 A1、按 1x 尺寸展示（PNG alpha 透明，正文透出）
"""

import tempfile
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter

from .. import renderer
from ..models import WatermarkOptions

_DEFAULT_COL_PX = 64   # 8.43 字符列宽 ≈ 64px
_DEFAULT_ROW_PX = 20   # 15pt 行高 ≈ 20px
_MAX_EDGE_PX = 5000    # 防异常超大工作表撑爆图片


def _sheet_extent_px(ws) -> tuple[int, int]:
    """估算工作表已用区域像素（96dpi 口径）。"""
    w = 0
    for c in range(1, ws.max_column + 1):
        dim = ws.column_dimensions.get(get_column_letter(c))
        w += round(dim.width * 7 + 5) if (dim and dim.width) else _DEFAULT_COL_PX
    h = 0
    for r in range(1, ws.max_row + 1):
        dim = ws.row_dimensions.get(r)
        h += round(dim.height * 96 / 72) if (dim and dim.height) else _DEFAULT_ROW_PX
    return min(max(w, 800), _MAX_EDGE_PX), min(max(h, 600), _MAX_EDGE_PX)


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    wb = load_workbook(str(src))
    tmp_files: list[Path] = []
    try:
        for ws in wb.worksheets:
            w_px, h_px = _sheet_extent_px(ws)
            layer = renderer.render_layer(w_px * 2, h_px * 2, options.style)  # 2x 渲染防缩放发虚
            tmp = renderer.temp_png_file(layer)
            tmp_files.append(tmp)
            img = XLImage(str(tmp))
            img.width, img.height = w_px, h_px  # 按 1x 展示，清晰度来自 2x 数据
            ws.add_image(img, "A1")
        wb.save(str(dst))
    finally:
        for t in tmp_files:  # openpyxl save 时才读文件，保存完再清理
            t.unlink(missing_ok=True)
    return "renderer"
