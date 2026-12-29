"""工具函数：文件名模板、冲突改名、字体解析。规格：docs/03-核心引擎设计.md §4。"""

import re
from datetime import date
from pathlib import Path

# Windows 文件名非法字符
_ILLEGAL = re.compile(r'[\\/:*?"<>|]')

DEFAULT_TEMPLATE = "{name}-水印{ext}"

# 字体探测顺序（Windows 自带 → Linux 随包）
_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyh.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\simsun.ttf",
    "/usr/share/fonts/watermark/SourceHanSansSC-Regular.otf",
    str(Path(__file__).resolve().parent.parent / "server" / "fonts" / "SourceHanSansSC-Regular.otf"),
]


def render_name(template: str, src: Path, index: int = 0) -> str:
    """渲染输出文件名。占位符：{name} {ext} {date} {n}。

    渲染后清洗 Windows 非法字符；结果为空回退默认模板。
    """
    ext = src.suffix  # 含点
    name = src.stem
    rendered = template.format(name=name, ext=ext, date=date.today().strftime("%Y%m%d"), n=index + 1)
    rendered = _ILLEGAL.sub("_", rendered).strip()
    if not rendered:
        rendered = DEFAULT_TEMPLATE.format(name=name, ext=ext)
    return rendered


def unique_path(target: Path) -> Path:
    """目标存在时自动追加 (1)(2)…，永不覆盖已有文件（含源文件）。"""
    if not target.exists():
        return target
    stem, suffix = target.stem, target.suffix
    for i in range(1, 10000):
        candidate = target.with_name(f"{stem}({i}){suffix}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"无法生成不冲突的文件名：{target}")


def resolve_font() -> str:
    """返回首个可用的中文字体路径；找不到返回空串（reportlab 回退 Helvetica，中文会乱码）。"""
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return ""


def hex_to_rgb(color: str) -> tuple[float, float, float]:
    """'#RRGGBB' → (r,g,b) 0~1 浮点；非法输入回退灰色。"""
    try:
        c = color.lstrip("#")
        if len(c) != 6:
            raise ValueError
        r, g, b = (int(c[i : i + 2], 16) / 255 for i in (0, 2, 4))
        return r, g, b
    except ValueError:
        return (0.5, 0.5, 0.5)
