# Watermark Studio

批量给 **PDF / Word / Excel / PPT** 添加文字水印的本地工具，两种形态共用一个核心引擎：

- **桌面版**：Windows 免安装 exe，全程本地处理，不上传文件
- **小程序版**：微信小程序 + FastAPI 后端云端处理（文件即处理即删）

## 快速开始（开发）

```bash
cd watermark-studio
pip install -r requirements.txt

# M1 完成后可用：
python cli.py 文件1.pdf 文件2.docx -t "内部资料 禁止外传" -o ./out --template "{name}-水印{ext}"
```

## 文档（开发唯一依据，按此实施）

| 文档 | 内容 |
|---|---|
| [docs/01-技术调研.md](docs/01-技术调研.md) | 格式原理、库选型与协议、竞品结论、风险清单 |
| [docs/02-架构设计.md](docs/02-架构设计.md) | 一核多端架构、目录结构、关键决策 |
| [docs/03-核心引擎设计.md](docs/03-核心引擎设计.md) | 数据模型、API 规格、四格式实现要点、错误约定 |
| [docs/04-桌面版exe开发指南.md](docs/04-桌面版exe开发指南.md) | GUI 布局、线程模型、PyInstaller 打包 |
| [docs/05-小程序版开发指南.md](docs/05-小程序版开发指南.md) | HTTP 契约、小程序页面、部署与合规清单 |
| [docs/06-测试与打包.md](docs/06-测试与打包.md) | 自动化断言、用例清单、发布流程 |
| [docs/07-开发路线图.md](docs/07-开发路线图.md) | M1→M3→P1/P2 任务分解 |
| [docs/08-格式扩展方案.md](docs/08-格式扩展方案.md) | 支持格式扩到 14→20+ 的分层方案（图片/网页/模板/heic/gif/老格式/视频） |

## 目录

```
watermark_studio/   核心引擎（桌面/服务端共用）
cli.py              命令行入口（M1 验证用）
desktop/            桌面版 GUI → exe
server/             FastAPI 后端（小程序用）
miniprogram/        微信小程序前端
tests/              测试与样例生成
docs/               设计文档
```

## 里程碑

- [x] M1 核心引擎 + CLI
- [x] M2 桌面版 exe
- [ ] M3 小程序版上线

## License / 开源许可

Watermark Studio is licensed under the [Apache License 2.0](LICENSE) (Apache-2.0). Third-party components remain subject to their respective licenses and notices.

本项目采用 [Apache License 2.0](LICENSE) 开源许可证（Apache-2.0）。第三方组件仍遵循各自许可证及版权声明。

## 协议说明

依赖全为 BSD/MIT 系（pypdf、reportlab、python-docx、openpyxl、python-pptx、FastAPI、customtkinter），可闭源商用。详见 01 文档 §3。
