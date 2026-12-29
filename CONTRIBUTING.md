# Contributing / 贡献指南

**English** | [简体中文](#简体中文)

Thanks for contributing to Watermark Studio. Please read the [Code of Conduct](CODE_OF_CONDUCT.md) and [Security Policy](SECURITY.md) first.

## Before opening a pull request

1. Check existing issues for duplicates; discuss significant features, API or behavior changes before undertaking them.
2. Fork the public repository and create a descriptive branch from the current default branch (`main`). Keep each change focused. Do not include internal code, personal files, credentials or generated data.
3. Python 3.10+ syntax; Python 3.12 is the service baseline. From the repository root, install dependencies and run the relevant CLI/core tests:

```bash
python -m pip install -r requirements.txt
python cli.py --help
python -m pytest tests
```

Use generated, non-sensitive fixtures. Report optional dependency or environment skips (LibreOffice, rendering or fonts) separately from passes. For API changes install `server/requirements.txt`, use a disposable writable `WM_JOBS_DIR`, bind locally, and test health, upload, download and cleanup without real documents. The Dockerfile is not verified as directly buildable in the public checkout; see the README before testing it.

4. Update affected English and Chinese documentation together. Explain behavior changes, limitations, tests executed and any skipped checks in the PR; use the relevant issue/PR template. Never describe untested behavior as validated.
5. By submitting a contribution, confirm you have the right to contribute it under this repository's [Apache License 2.0](LICENSE), preserving applicable third-party licenses, notices and attribution. Do not include material you are not authorized to share.

Maintainers review contributions and may request changes. Merging or release timing is not guaranteed.

## 简体中文

感谢参与 Watermark Studio。请先阅读[行为准则](CODE_OF_CONDUCT.md)和[安全政策](SECURITY.md)。

### 提交 Pull Request 前

1. 检索已有 Issue，避免重复；较大的功能、接口或行为变化建议先讨论。
2. Fork 公开仓库，从当前默认分支（`main`）建立描述清晰的分支，保持改动聚焦。不要包含内部代码、个人文件、凭据或生成数据。
3. 源码采用 Python 3.10+ 语法，服务基线为 Python 3.12。在仓库根目录安装依赖并运行相关 CLI/核心测试：

```bash
python -m pip install -r requirements.txt
python cli.py --help
python -m pytest tests
```

使用生成的非敏感测试样本。LibreOffice、渲染或字体等可选依赖/环境导致的跳过项需单独报告，不计为通过。API 改动需安装 `server/requirements.txt`，使用可写的临时 `WM_JOBS_DIR`，仅绑定本机，使用合成文件测试健康检查、上传、下载及清理。公开仓库 Dockerfile 尚未验证可直接构建，请先参阅 README。

4. 同步更新受影响的中英文文档；在 PR 中说明行为变化、适用限制、实际测试及跳过情况，并使用相应的 Issue/PR 模板。不得将未测试行为描述为已验证。
5. 提交贡献时请确认你有权按照本仓库的 [Apache License 2.0](LICENSE) 提供该贡献，并保留适用的第三方许可证、版权声明及署名。不要提交无权分享的材料。

维护者会审阅贡献，并可能提出修改意见。不保证合并或发布时间。
