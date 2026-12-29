"""HTML/网页水印处理器：注入 CSS 平铺层。规格：docs/08-格式扩展方案.md §2.2。

- 在 </head>（无则 <body> 后，再无则文件尾）注入 <style>+固定全屏 div
- SVG 由 renderer.render_svg_datauri 生成；幂等（检查 .wm-x 标记）
- 编码探测：utf-8 → gbk → latin-1；保留原编码写回
"""

import codecs
from pathlib import Path

from .. import renderer
from ..models import WatermarkOptions
from .engine_errors import WatermarkError

_MARK = "wm-x-layer"
_INJECT = (
    '<style>.{mark}{{position:fixed;inset:0;pointer-events:none;z-index:2147483647;'
    'background:url("{uri}") repeat;}}</style>'
    '<div class="{mark}" data-watermark="1"></div>'
)


def _decode(raw: bytes) -> tuple[str, str]:
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return raw.decode(enc), enc
        except (UnicodeDecodeError, LookupError):
            continue
    raise WatermarkError("corrupt", "HTML 编码无法识别")


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    raw = src.read_bytes()
    html, enc = _decode(raw)
    if _MARK in html:
        html = None  # 已有水印：跳过（幂等），直接复制
    if html is not None:
        uri = renderer.render_svg_datauri(options.style)
        inject = _INJECT.format(mark=_MARK, uri=uri)
        lowered = html.lower()
        if "</head>" in lowered:
            i = lowered.index("</head>")
            html = html[:i] + inject + html[i:]
        elif "<body" in lowered:
            i = lowered.index("<body")
            i = lowered.index(">", i) + 1
            html = html[:i] + inject + html[i:]
        else:
            html = html + inject
    dst.write_bytes(html.encode(enc) if isinstance(html, str) else raw)
    return "css-inject"
