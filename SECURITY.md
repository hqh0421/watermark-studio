# Security policy / 安全政策

**English** | [简体中文](#简体中文)

## Reporting a vulnerability

Please report plausible vulnerabilities affecting the public Watermark Studio repository, including unsafe document/image parsing; upload or download authorization; path traversal; filename collisions that overwrite data; resource exhaustion; temporary job storage, retention and cleanup; unsafe rendering, font or converter dependencies; desktop packaging or mini-program integration.

- Go to the repository's [Security tab](https://github.com/hqh0421/watermark-studio/security). If **Report a vulnerability** (private vulnerability reporting) is available, use it to share details privately.
- If no private-reporting option is available, open a public issue only to ask maintainers for a secure contact channel. **Do not include vulnerability details, proof of concept, screenshots, sensitive files or reproduction steps in a public issue.** Wait until an appropriate private channel is agreed.
- In the private report, include the affected commit or version, environment, impact, minimal safe reproduction and any suggested mitigation.
- Use invented files and synthetic job identifiers only. Never upload original customer documents, private images, actual job download links, AppIDs, tokens or unredacted logs. Test resource limits only against your isolated local copy with bounded samples.

Please allow maintainers to investigate and coordinate disclosure before making technical details public. Reporting does not authorize testing against other people's systems. No supported-version schedule or response-time guarantee is published; use the latest public source when feasible and specify the exact commit tested.

## 简体中文

### 漏洞报告

请报告影响 Watermark Studio 公开仓库的真实或疑似安全漏洞，包括文档或图片解析不安全、上传和下载授权、路径穿越、同名覆盖导致的数据丢失、资源耗尽、临时任务目录和留存清理、渲染/字体/转换器依赖、桌面打包或小程序集成。

- 进入仓库的 [Security 标签页](https://github.com/hqh0421/watermark-studio/security)。如已开启 **Report a vulnerability** 私密漏洞报告功能，请通过此渠道提交。
- 若未显示私密报告入口，仅可在公开 Issue 询问维护者如何建立安全联系渠道。**不要在公开 Issue 中披露漏洞详情、利用示例、截图、敏感文件或复现步骤。** 等适当的私密渠道确认后再提交详情。
- 私密报告应包含受影响的提交或版本、环境、风险影响、最小安全复现及可能的缓解措施。
- 仅使用自制文件和合成任务标识。不要上传客户原始文档、私密图片、真实任务下载链接、AppID、令牌或未脱敏日志。资源限制测试仅在隔离的本地副本上使用有界样本。

请留出时间供维护者调查并协调披露，再公开技术详情。报告漏洞不代表获得测试他人系统的授权。目前未公布受支持版本计划或响应时限承诺；如条件允许请使用最新公开源码，并注明实际测试的提交。
