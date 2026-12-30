"""Local batch watermark CLI; see --help for examples and recipient tracing."""
import argparse
import csv
import json
import sys
from pathlib import Path

from watermark_studio import Layout, TextStyle, WatermarkOptions, add_watermark, __version__
from watermark_studio.distribution import distribute
from watermark_studio.formats import SUPPORTED_EXTENSIONS


def _collect(inputs, output, trace):
    files = []
    output = Path(output).resolve()
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            if trace and p.resolve() == output:
                raise ValueError("Use a separate output directory when scanning folders for trace distribution")
            files.extend(f for f in sorted(p.rglob("*"))
                         if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
                         and (not trace or not f.resolve().is_relative_to(output)))
        elif p.is_file():
            files.append(p)
        else:
            raise ValueError(f"Input does not exist: {p}")
    return files


def _failure(message, machine=False):
    if machine:
        print(json.dumps({"status": "error", "error": message}, ensure_ascii=True))
    else:
        print(message, file=sys.stderr)
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Watermark Studio local batch tool")
    parser.add_argument("inputs", nargs="+", help="Input files or directories")
    parser.add_argument("-t", "--text", default="内部资料 禁止外传", help="Watermark text / trace label")
    parser.add_argument("-o", "--output", required=True, help="Output directory")
    parser.add_argument("--template", default="{name}-水印{ext}",
                        help="Output filename template (trace mode uses fixed unique IDs)")
    parser.add_argument("--layout", choices=[x.value for x in Layout], default="tile")
    parser.add_argument("--rotation", type=int, default=45, help="Clockwise degrees")
    parser.add_argument("--opacity", type=float, default=0.15)
    parser.add_argument("--font-size", type=int, default=36)
    parser.add_argument("--color", default="#808080")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--recipients", type=Path,
                        help="UTF-8/BOM CSV with recipient or 接收方 column (local trace distribution)")
    parser.add_argument("--json", action="store_true", help="Print structured JSON result")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    try:
        if not 0 < args.opacity <= 1 or not 8 <= args.font_size <= 144 or not 1 <= args.workers <= 8:
            raise ValueError("Use opacity >0–1, font size 8–144, workers 1–8")
        files = _collect(args.inputs, args.output, bool(args.recipients))
        if not files:
            raise ValueError("No supported files")
        options = WatermarkOptions(
            style=TextStyle(content=args.text, font_size=args.font_size, color=args.color,
                            opacity=args.opacity, rotation=args.rotation, layout=Layout(args.layout)),
            name_template=args.template, output_dir=Path(args.output), max_workers=args.workers,
        )
        manifest = None
        if args.recipients:
            report = distribute(files, options, args.recipients)
            results, manifest = report.results, report.manifest
        else:
            results = add_watermark(files, options)
    except (OSError, ValueError, RuntimeError, KeyError, UnicodeError, csv.Error) as exc:
        return _failure(str(exc)[:300], args.json)
    ok = sum(r.success for r in results)
    if args.json:
        print(json.dumps({
            "status": "complete" if ok == len(results) else "partial",
            "success": ok, "total": len(results),
            "manifest": str(manifest) if manifest else None,
            "results": [{"input": str(r.input), "output": str(r.output) if r.success and r.output else None,
                         "success": r.success, "error": r.error} for r in results],
        }, ensure_ascii=True))
    else:
        for r in results:
            if r.success:
                print(f"OK {r.input.name} -> {r.output} ({r.elapsed_ms} ms)")
            else:
                print(f"ERROR {r.input.name}: {r.error}", file=sys.stderr)
        print(f"完成 {ok}/{len(results)}")
        if manifest:
            print(f"本地追溯清单（不要外发）: {manifest}")
    return 0 if ok == len(results) else 2


if __name__ == "__main__":
    sys.exit(main())
