# 04 · 桌面版（exe）开发指南

> 目标：Windows 免安装单文件 exe，拖文件进来、设参数、点开始、看结果。全程本地，不上传。

## 1. 技术栈

| 项 | 选择 | 理由 |
|---|---|---|
| GUI | customtkinter (MIT) | 现代 Dark 风格、零学习成本、打包体积小 |
| 打包 | PyInstaller | 单 exe 交付；产物可闭源分发 |
| 线程模型 | GUI 主线程 + `threading.Thread` 跑引擎 | 防界面卡死；结果通过 `queue.Queue` 回传 |

## 2. 界面布局（单窗口，从上到下）

```
┌──────────────────────────────────────────────┐
│ Watermark Studio          [暗色切换]           │
├──────────────────────────────────────────────┤
│ ① 文件区                                      │
│  [添加文件] [添加文件夹] [清空]                 │
│  （或直接拖拽文件/文件夹到窗口任意位置）         │
│  ┌────────────────────────────────────────┐  │
│  │ 列表：文件名 | 格式 | 大小 | 状态(✓/✗)   │  │
│  └────────────────────────────────────────┘  │
│ ② 水印设置                                    │
│  文字内容 [内部资料 禁止外传____]               │
│  字号 [36]  颜色 [■#808080]  透明度 [─●─15%]  │
│  旋转 [45°]  布局 (●平铺 ○居中 ○底部)          │
│  ⚠ Excel 文件：水印在打印/页面布局视图可见      │
│ ③ 输出设置                                    │
│  输出目录 [...\watermarked] [浏览...]      │
│  文件名模板 [{name}-水印{ext}]  [恢复默认]      │
│  ☑ 保留原文件（永远默认勾选，不给取消）          │
├──────────────────────────────────────────────┤
│ 进度条 ▓▓▓▓▓░░░░░ 12/20                       │
│ [开始处理]  [打开输出目录]                      │
└──────────────────────────────────────────────┘
```

交互细节：
- 旋转角对 xlsx 文件自动禁用（格式不支持，见 03 文档 5.3）；
- "输出目录"默认值记住上次选择（存 `%APPDATA%/WatermarkStudio/config.json`）；
- 处理完成弹结果摘要：成功 N、失败 M（失败项可展开看 error 短码对应的人话）；
- 全程不移动/修改源文件。

## 3. 代码组织（desktop/）

```
desktop/
├── main.py          入口：初始化 GUI，启动事件循环
├── ui/
│   ├── app.py       主窗口与组件布局
│   ├── file_list.py 文件列表组件（增删、状态刷新）
│   └── worker.py    后台线程：调 watermark_studio.add_watermark，queue 回传
└── build.spec       PyInstaller 配置
```

核心调用（worker.py 里就这几行）：

```python
from watermark_studio import add_watermark, WatermarkOptions, TextStyle

options = WatermarkOptions(
    style=TextStyle(content=..., font_size=..., color=..., opacity=..., rotation=..., layout=...),
    output_dir=Path(chosen_dir),
    name_template=template_str,
)
results = add_watermark(file_list, options)
```

> 引擎按文件逐个完成即写入结果——M2 后期可给 engine 加 `progress_callback`，GUI 实时刷新进度条（接口预留，不阻塞 M2 交付）。

## 4. 打包（build 命令）

```bash
pip install pyinstaller
pyinstaller desktop/build.spec
# 产物在 dist/WatermarkStudio/ （onedir 启动更快）或 dist/WatermarkStudio.exe
```

build.spec 要点：
- `hiddenimports`: 无（纯 Python 依赖 PyInstaller 都能扫到）；
- `excludes`: `['tkinter.test', 'unittest', 'pydoc_data', 'test']` 减体积；
- 图标：`icon='assets/icon.ico'`（先用占位图，P2 换正式设计）；
- `console=False`（无黑窗）；
- 产出体积预期 30~45MB（含 pypdf/reportlab/python-docx/openpyxl/python-pptx/customtkinter）。

## 5. 分发注意

1. **杀软误报**：PyInstaller 单 exe 常见。缓解：onedir 模式误报率低；长期方案买代码签名证书（P2）；
2. 首次运行 Windows SmartScreen 蓝框 → 用户点"仍要运行"，README 里写引导；
3. 免疫坏文件：引擎已保证单文件异常不崩批次，GUI 额外兜底 `try/except` 防 UI 崩溃；
4. 不写注册表、不留残余，卸载即删文件夹（卖点，README 说明）。

## 6. 验收标准（M2 完成的定义）

1. 双击 exe 可用，无控制台窗口；
2. 拖拽 20 个混合格式文件进窗口 → 开始 → 全部输出到所选目录，进度条与结果列表正确；
3. 修改模板为 `{name}_{date}{ext}` 输出文件名符合预期；同名再跑一次生成 `(1)` 副本；
4. 处理过程中界面可响应（可点取消，见 P1）；
5. 在未安装 Python 的干净 Windows 10/11 机器上运行通过。
