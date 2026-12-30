# Watermark Studio

**English** | [简体中文](README.zh-CN.md)

A lightweight, local-first watermark and document distribution tool. Personalize visible watermarks for recipients without uploading source files. Use the Windows desktop interface or command line; the optional HTTP service and mini-program remain separate prototypes.

## What it does

- Batch files or recursively scan folders; configure watermark text, layout (tile, center or bottom), rotation, opacity, size, color and output naming.
- Write separate output files, with per-file success/failure results and handling for existing output paths. Same-batch duplicate basenames are given independent filenames automatically.
- Reuse a Python watermark engine across the CLI, desktop worker and FastAPI service.

| Inputs | Processing and output |
|---|---|
| PDF, DOCX, XLSX, PPTX | Format-specific document overlays; XLSX inserts a worksheet image. Encrypted/signed PDFs and protected/signed modern Office documents are rejected. |
| JPG/JPEG, PNG, BMP, WEBP, TIFF/TIF, GIF | Image or GIF overlays; HEIC/HEIF requires `pillow-heif`. |
| HTML/HTM | Injects a CSS/SVG watermark layer. |
| DOTX, XLTX, POTX | Reuses the matching Office document handler. Verify template compatibility in your target application. |
| DOC, XLS, PPT | Requires LibreOffice (`soffice`); converts to DOCX, XLSX or PPTX respectively before watermarking. |

PDF requires a supported local font; on Linux, configure the documented Source Han Sans font location before processing PDFs. Watermarks are visible markings, not encryption, access control or tamper-proof protection. Rendering can vary by document viewer, fonts and format; verify output before distribution. Use a separate output directory and keep originals backed up.

## Run locally

The source uses Python 3.10+ syntax; Python 3.12 is the service image baseline. From the repository root:

```bash
python -m pip install -r requirements.txt
python cli.py sample.pdf sample.docx -t "Internal use only" -o out --template "{name}-watermarked{ext}"
python cli.py --help
```

On Windows, launch the GUI with `python desktop/main.py`. For a Windows executable, see [desktop/build.py](desktop/build.py) (Nuitka and a compatible build environment are required). The source checkout does not itself contain a released executable.


## Recipient-specific local distribution (v0.3 source)

For confidential quotations, technical drawings or product files, create a separate visible-watermarked copy for each intended recipient. **No upload, account, database or running service is required.**

1. Prepare a UTF-8 CSV (UTF-8 BOM from Excel is accepted) with a `recipient` or `接收方` column. For example:

   ```csv
   recipient
   Distributor A
   Distributor B
   ```

2. In the Windows desktop app, add source files, select an output directory and choose the optional CSV list. Start processing. In the CLI, the equivalent is:

   ```bash
   python cli.py quotation.pdf drawing.png -t "Confidential" -o out --recipients recipients.csv --layout tile --opacity 0.30 --json
   ```

3. A new `wm-distribution-<batch-id>/` contains `copies/recipient-001/`, `copies/recipient-002/`, and a local `manifest.json`. Each copy contains a distinct visible ID, recipient, UTC timestamp and the chosen label. Filenames include the opaque ID, not recipient names. Look up a visible ID in the private manifest; the original and output SHA-256 hashes allow comparison of exact files.

Keep the CSV and manifest private. **Only distribute files whose manifest item is `created`**; a `pending`/failed item is not a verified output. The manifest is plain local JSON, not a signed or tamper-proof audit log. A mark can be removed or forged; a matching ID points to the intended recipient, not proof of who leaked it. No hidden watermark, metadata tracking, remote monitoring or MCP service is provided.

Trace mode supports PDF, DOCX, XLSX, PPTX and static JPG/JPEG, PNG, BMP, WEBP and TIFF/TIF; legacy Office, HTML, GIF and templates remain available only in ordinary mode. It processes serially, with up to 500 recipients, 1,000 copies and a 256 KiB CSV per batch. Choose an explicit output directory and retain originals. Use recipient labels (up to 48 characters), not unnecessary personal information. Protected/signed PDF or protected/signed modern Office documents are rejected rather than stripping security. Multi-frame static images and images over 64 megapixels are rejected to avoid losing frames or exhausting memory. A supported CJK font is required for trace mode. The mark is fitted to the visible page or image; verify readability and appearance, especially Office printing, fonts and complex layouts, before sharing. Word linked headers across different page sizes are rejected rather than silently clipping.

`--json` gives local automation a structured outcome and manifest path (exit 0 all successful, 2 partial/failed files, 1 invalid input). Without a CSV the original single-watermark workflow remains available.


## Architecture

![Watermark Studio architecture](docs/images/architecture.en.svg)

- [CLI](cli.py) and [desktop worker](desktop/ui/worker.py) call the local core directly; they do not send source files to the server.
- The [engine](watermark_studio/engine.py) dispatches by extension to [format handlers](watermark_studio/formats/), which use format-specific libraries and the shared [renderer](watermark_studio/renderer.py).
- The optional [FastAPI service](server/app/main.py) accepts files, invokes the same engine in a worker thread and returns download links. The mini-program uses these HTTP endpoints.

## API and mini-program development

For local development, install the server dependencies and set `WM_JOBS_DIR` to a writable, disposable directory before starting:

```bash
python -m pip install -r server/requirements.txt
python -m uvicorn server.app.main:app --host 127.0.0.1 --port 8000
```

- `GET /api/health`: service health; interactive API schema at `/docs`.
- `POST /api/watermark`: multipart files plus JSON options; returns job ID, per-file result and expiry time.
- `GET /api/file/{job_id}/{filename}`: retrieve a processed file.
- The service rejects files exceeding 10 MiB after reading them, limits watermarking requests to 30/minute per client IP and sweeps job directories older than 30 minutes approximately every 5 minutes. This is not guaranteed immediate or secure erasure.
- Open the [mini-program](miniprogram/) with WeChat Developer Tools and configure your own registered AppID and service URL. The public configuration uses a placeholder; publication is not included.

The [Dockerfile](server/Dockerfile) is a deployment starting point, not a verified ready-to-build image: its font asset and requirements paths need adjustment for the public checkout. The API has no application-level user authentication in this snapshot. Do not expose it directly to the public internet or send sensitive files; configure identity, access controls, upload limits, isolation and HTTPS before deployment.

## Development and documentation

```bash
python -m pytest tests
```

The [tests](tests/) cover the core and format handlers, including optional environment-dependent checks. Some require extra software for rendering or conversion; inspect skips rather than treating them as passes.

Chinese technical documentation: [architecture](docs/02-架构设计.md), [core engine](docs/03-核心引擎设计.md), [format extension](docs/08-格式扩展方案.md), [desktop guide](docs/04-桌面版exe开发指南.md), [mini-program guide](docs/05-小程序版开发指南.md), [testing and packaging](docs/06-测试与打包.md).

## License

Licensed under the [Apache License 2.0](LICENSE) (Apache-2.0). Third-party components, fonts and tools remain subject to their respective licenses and notices.

## Community and security

- [Security policy](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md)
- Use [GitHub Issues](https://github.com/hqh0421/watermark-studio/issues) for non-security bugs and feature requests; follow the security policy for potential vulnerabilities.
