# Watermark Studio

**English** | [简体中文](README.zh-CN.md)

A batch text-watermarking toolkit for documents and images. Process files locally with the command line or Windows desktop interface, or use the self-hosted API and WeChat mini-program prototype when uploading files is appropriate.

## What it does

- Batch files or recursively scan folders; configure watermark text, layout (tile, center or bottom), rotation, opacity, size, color and output naming.
- Write separate output files, with per-file success/failure results and handling for existing output paths. Use a unique template such as `{name}-{n}{ext}` for repeated basenames within the same batch.
- Reuse a Python watermark engine across the CLI, desktop worker and FastAPI service.

| Inputs | Processing and output |
|---|---|
| PDF, DOCX, XLSX, PPTX | Format-specific document overlays; XLSX inserts a worksheet image. |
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
