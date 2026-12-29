"""命令行入口（M1 验证用）：

    python cli.py <文件或目录...> -t "内部资料" -o out/ [--template "{name}-水印{ext}"]
                  [--layout tile|center|bottom] [--rotation 45] [--opacity 0.15]
                  [--font-size 36] [--color #808080]
"""

import argparse
import sys
from pathlib import Path

from watermark_studio import Layout, TextStyle, WatermarkOptions, add_watermark, __version__
from watermark_studio.formats import SUPPORTED_EXTENSIONS


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="批量文档水印工具（CLI）")
    parser.add_argument("inputs", nargs="+", help="文件或目录（目录自动扫描支持格式）")
    parser.add_argument("-t", "--text", default="内部资料 禁止外传", help="水印文字")
    parser.add_argument("-o", "--output", required=True, help="输出目录")
    parser.add_argument("--template", default="{name}-水印{ext}", help="文件名模板")
    parser.add_argument("--layout", choices=[x.value for x in Layout], default="tile")
    parser.add_argument("--rotation", type=int, default=45)
    parser.add_argument("--opacity", type=float, default=0.15)
    parser.add_argument("--font-size", type=int, default=36)
    parser.add_argument("--color", default="#808080")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    files: list[Path] = []
    for raw in args.inputs:
        p = Path(raw)
        if p.is_dir():
            files += [f for f in sorted(p.rglob("*"))
                      if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS]
        elif p.is_file():
            files.append(p)
        else:
            print(f"✗ 路径不存在：{p}", file=sys.stderr)

    if not files:
        print("没有可处理的文件（支持：" + " ".join(SUPPORTED_EXTENSIONS) + "）", file=sys.stderr)
        return 1

    options = WatermarkOptions(
        style=TextStyle(content=args.text, font_size=args.font_size, color=args.color,
                        opacity=args.opacity, rotation=args.rotation, layout=Layout(args.layout)),
        name_template=args.template,
        output_dir=Path(args.output),
        max_workers=args.workers,
    )
    results = add_watermark(files, options)

    ok = 0
    for r in results:
        if r.success:
            ok += 1
            print(f"✓ {r.input.name} → {r.output}（{r.elapsed_ms}ms，字体：{r.font_used}）")
        else:
            print(f"✗ {r.input.name}：{r.error}", file=sys.stderr)
    print(f"\n完成 {ok}/{len(results)}")
    return 0 if ok == len(results) else 2


if __name__ == "__main__":
    sys.exit(main())
