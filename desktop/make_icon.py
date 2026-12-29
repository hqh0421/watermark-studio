"""生成应用图标 desktop/assets/icon.ico。

设计：水墨青(#0A6C74)圆角方块底 + 45° 半透明白 "W"（水印意象）。
运行：.venv/Scripts/python.exe desktop/make_icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "assets" / "icon.ico"
BASE = 512


def build() -> Image.Image:
    img = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 圆角方块底
    radius = BASE // 5
    d.rounded_rectangle([0, 0, BASE - 1, BASE - 1], radius=radius, fill=(10, 108, 116, 255))  # #0A6C74

    # 45° 水印字 "W"，半透明白——正是"文档水印"的产品意象
    layer = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    font = None
    for name in ("msyhbd.ttc", "msyh.ttc", "arialbd.ttf"):
        try:
            font = ImageFont.truetype(f"C:/Windows/Fonts/{name}", 300)
            break
        except OSError:
            continue
    text_layer = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    td.text((BASE / 2, BASE / 2), "W", font=font, fill=(255, 255, 255, 230), anchor="mm")
    text_layer = text_layer.rotate(45, resample=Image.BICUBIC, center=(BASE / 2, BASE / 2))
    layer = Image.alpha_composite(layer, text_layer)
    img = Image.alpha_composite(img, layer)
    return img


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img = build()
    img.save(OUT, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print(f"icon saved: {OUT}")
