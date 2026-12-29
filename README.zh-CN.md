# Watermark Studio

[English](README.md) | **简体中文**

面向文档与图片的批量文字水印工具。可通过命令行或 Windows 桌面界面在本地处理文件，也提供自建 API 与微信小程序原型，适用于允许上传文件的场景。

## 核心功能

- 批量处理文件或递归扫描文件夹，自定义水印文字、布局（平铺、居中、底部）、旋转角度、透明度、字号、颜色和输出命名。
- 默认命名策略生成独立输出，处理已存在的输出路径冲突，并返回逐文件的成功或失败结果。同批次存在相同文件名时，使用 `{name}-{n}{ext}` 等唯一命名模板。
- 命令行、桌面后台线程与 FastAPI 服务共用 Python 水印引擎。

| 输入文件 | 处理和输出方式 |
|---|---|
| PDF、DOCX、XLSX、PPTX | 按文档格式覆盖水印；XLSX 插入工作表图片。 |
| JPG/JPEG、PNG、BMP、WEBP、TIFF/TIF、GIF | 图片或动图合成；HEIC/HEIF 需要 `pillow-heif`。 |
| HTML/HTM | 注入 CSS/SVG 水印层。 |
| DOTX、XLTX、POTX | 复用对应 Office 文档处理器，请在目标软件中验证模板兼容性。 |
| DOC、XLS、PPT | 需要 LibreOffice（`soffice`），先转为 DOCX、XLSX 或 PPTX，再加水印。 |

PDF 需要支持的本地字体；Linux 下需按技术文档配置思源字体路径后处理 PDF。水印是可见标记，不是加密、访问控制或防篡改机制。文档阅读器、字体及格式会影响渲染效果，分发前应检查产物；建议使用独立输出目录并保留原件备份。

## 本地运行

源码采用 Python 3.10+ 语法；服务镜像以 Python 3.12 为基线。在仓库根目录执行：

```bash
python -m pip install -r requirements.txt
python cli.py sample.pdf sample.docx -t "Internal use only" -o out --template "{name}-watermarked{ext}"
python cli.py --help
```

Windows 下运行 `python desktop/main.py` 即可启动 GUI。若需构建 Windows 可执行文件，请参考 [desktop/build.py](desktop/build.py)（需要 Nuitka 和兼容的编译环境）；源码仓库本身未附已发布的可执行文件。

## 架构

![Watermark Studio 架构](docs/images/architecture.zh-CN.svg)

- [命令行](cli.py) 和 [桌面后台线程](desktop/ui/worker.py) 直接调用本地引擎，不向服务端发送源文件。
- [核心引擎](watermark_studio/engine.py) 根据扩展名分派至 [格式处理器](watermark_studio/formats/)，使用各格式库及共享 [渲染器](watermark_studio/renderer.py)。
- 可选的 [FastAPI 服务](server/app/main.py) 接收文件，在后台线程调用相同引擎，并返回下载链接。小程序通过 HTTP 调用服务。

## API 与小程序开发

本地开发时安装服务端依赖，启动前将 `WM_JOBS_DIR` 设置为可写的临时目录：

```bash
python -m pip install -r server/requirements.txt
python -m uvicorn server.app.main:app --host 127.0.0.1 --port 8000
```

- `GET /api/health`：健康检查；交互式接口文档位于 `/docs`。
- `POST /api/watermark`：multipart 文件及 JSON 参数，返回任务 ID、逐文件结果和过期时间。
- `GET /api/file/{job_id}/{filename}`：下载处理后的文件。
- 服务读取文件后拒绝超过 10 MiB 的文件，每客户端 IP 每分钟限制 30 次水印处理请求，约每 5 分钟清扫超过 30 分钟的任务目录。不保证立即清除或安全擦除。
- 使用微信开发者工具打开 [小程序源码](miniprogram/)，配置自己的注册 AppID 和服务地址。公开配置使用占位值，尚不包含发布上线。

[Dockerfile](server/Dockerfile) 仅作为部署起点；公开源码中的字体资源及依赖路径仍需调整，未验证可直接构建。当前 API 未实现应用级用户认证，不应直接暴露公网或上传敏感文件；部署前需落实身份认证、访问控制、上传限制、隔离及 HTTPS。

## 开发与文档

```bash
python -m pytest tests
```

[测试目录](tests/) 覆盖核心与格式处理器，其中部分检查依赖特定环境。渲染或转换可能需要额外软件，请留意跳过项，不将其视为通过。

技术文档：[架构设计](docs/02-架构设计.md)、[核心引擎](docs/03-核心引擎设计.md)、[格式扩展](docs/08-格式扩展方案.md)、[桌面开发](docs/04-桌面版exe开发指南.md)、[小程序开发](docs/05-小程序版开发指南.md)、[测试与打包](docs/06-测试与打包.md)。

## 开源许可

本项目采用 [Apache License 2.0](LICENSE)（Apache-2.0）。第三方组件、字体和工具仍遵循各自的许可证及版权声明。

## 社区与安全

- [安全政策](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md)
- 非安全缺陷及功能建议请通过 [GitHub Issues](https://github.com/hqh0421/watermark-studio/issues) 提交；疑似漏洞请按安全政策报告。
