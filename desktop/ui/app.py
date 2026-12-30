"""Watermark Studio 主窗口（customtkinter）。

视觉 tokens：desktop/ui/tokens.py（设计稿 desktop/design/design-tokens.md）
交互与业务逻辑见 docs/04-桌面版exe开发指南.md。
"""

import json
import queue
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

from watermark_studio import Layout

from . import tokens as T
from .worker import build_options, run_job, scan_directory

CONFIG_PATH = Path.home() / "AppData" / "Local" / "WatermarkStudio" / "config.json"
DEFAULT_TEXT = "内部资料 禁止外传"

ERROR_TEXT = {
    "unsupported": "不支持的文件格式",
    "encrypted": "PDF 已加密，无法添加水印",
    "corrupt": "文件损坏或无法读取",
    "not_found": "文件不存在",
    "no_font": "未找到系统中文字体",
    "protected_document": "文档受编辑保护或加密，未修改",
    "signed_document": "文档包含数字签名（或签名字段），未修改",
    "mark_too_small": "水印无法完整放入页面，请调整字号、布局或内容",
    "multi_frame": "多帧图片未处理，避免丢帧",
    "image_too_large": "图片超过 6400 万像素",
    "output_conflict": "输出冲突，源文件和既有文件未修改",
}


def _card(parent) -> ctk.CTkFrame:
    """统一卡片容器：白底 + 1px 描边 + 12 圆角。"""
    return ctk.CTkFrame(parent, fg_color=T.CARD, border_color=T.BORDER,
                        border_width=1, corner_radius=12)


def _label(parent, text, size=13, color=None, bold=False) -> ctk.CTkLabel:
    font = ctk.CTkFont(family=T.FONT_FAMILY, size=size, weight="bold" if bold else "normal")
    return ctk.CTkLabel(parent, text=text, text_color=color or T.TEXT, font=font, anchor="w")


def _secondary_button(parent, text, command, width=110) -> ctk.CTkButton:
    return ctk.CTkButton(parent, text=text, command=command, width=width,
                         height=34, corner_radius=8,
                         fg_color=T.CARD, border_color=T.BORDER, border_width=1,
                         hover_color="#FAFAF8", text_color=T.TEXT2,
                         font=ctk.CTkFont(family=T.FONT_FAMILY, size=13))


class App(ctk.CTk, TkinterDnD.Tk):
    """双继承 TkinterDnD.Tk 以获得 drop_target_register / dnd_bind 能力。"""

    def __init__(self):
        super().__init__()
        self.title("Watermark Studio")
        self.geometry("880x780")
        self.configure(fg_color=T.BG)
        ctk.set_appearance_mode("light")

        self.files: list[Path] = []
        self.working = False
        self.q: queue.Queue = queue.Queue()

        self._build_file_section()
        self._build_style_section()
        self._build_output_section()
        self._build_status_section()
        self._enable_drag_drop()
        self.after(100, self._poll_queue)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── ① 文件区 ──────────────────────────────────────────
    def _build_file_section(self):
        box = _card(self)
        box.pack(fill="x", padx=16, pady=(16, 8))
        head = ctk.CTkFrame(box, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 6))
        _label(head, "文件", 16, bold=True).pack(side="left")
        self.count_label = _label(head, "0", 13, T.TEXT2)
        self.count_label.pack(side="right")

        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack(fill="x", padx=16)
        _secondary_button(btns, "添加文件", self._add_files).pack(side="left", padx=(0, 8))
        _secondary_button(btns, "添加文件夹", self._add_folder).pack(side="left", padx=8)
        _secondary_button(btns, "清空", self._clear, width=80).pack(side="left", padx=8)

        ctk.CTkLabel(box, text="也可直接拖拽文件或文件夹到窗口任意位置",
                     text_color=T.TEXT3,
                     font=ctk.CTkFont(family=T.FONT_FAMILY, size=12)).pack(fill="x", padx=16, pady=(6, 0))

        self.file_list = ctk.CTkTextbox(
            box, height=130, fg_color=T.BG, text_color=T.TEXT,
            border_color=T.BORDER, border_width=1, corner_radius=8,
            font=ctk.CTkFont(family=T.FONT_FAMILY, size=13))
        self.file_list.pack(fill="x", padx=16, pady=(10, 6))

    # ── ② 水印设置 ────────────────────────────────────────
    def _build_style_section(self):
        box = _card(self)
        box.pack(fill="x", padx=16, pady=6)
        _label(box, "水印", 16, bold=True).pack(fill="x", padx=16, pady=(14, 8))

        row1 = ctk.CTkFrame(box, fg_color="transparent")
        row1.pack(fill="x", padx=16)
        _label(row1, "内容", 13, T.TEXT2).pack(side="left")
        self.text_entry = ctk.CTkEntry(
            row1, width=360, height=34, corner_radius=8,
            fg_color=T.BG, border_color=T.BORDER, text_color=T.TEXT,
            font=ctk.CTkFont(family=T.FONT_FAMILY, size=13))
        self.text_entry.insert(0, DEFAULT_TEXT)
        self.text_entry.pack(side="left", padx=8, pady=2)

        row2 = ctk.CTkFrame(box, fg_color="transparent")
        row2.pack(fill="x", padx=16, pady=8)
        _label(row2, "字号", 13, T.TEXT2).pack(side="left")
        self.size_var = ctk.StringVar(value="36")
        ctk.CTkEntry(row2, width=56, height=34, corner_radius=8, textvariable=self.size_var,
                     fg_color=T.BG, border_color=T.BORDER, text_color=T.TEXT).pack(side="left", padx=(6, 18))
        _label(row2, "透明度", 13, T.TEXT2).pack(side="left")
        self.opacity_var = ctk.DoubleVar(value=0.15)
        ctk.CTkSlider(row2, width=130, from_=0.05, to=0.5, variable=self.opacity_var,
                      progress_color=T.ACCENT, button_color=T.ACCENT,
                      button_hover_color=T.ACCENT_HOVER).pack(side="left", padx=(6, 10))
        self.opacity_label = _label(row2, "15%", 13, T.TEXT2)
        self.opacity_label.pack(side="left", padx=(0, 18))
        self.opacity_var.trace_add("write",
            lambda *_: self.opacity_label.configure(text=f"{self.opacity_var.get():.0%}"))
        _label(row2, "旋转", 13, T.TEXT2).pack(side="left")
        self.rot_var = ctk.StringVar(value="45")
        ctk.CTkEntry(row2, width=48, height=34, corner_radius=8, textvariable=self.rot_var,
                     fg_color=T.BG, border_color=T.BORDER, text_color=T.TEXT).pack(side="left", padx=6)

        row3 = ctk.CTkFrame(box, fg_color="transparent")
        row3.pack(fill="x", padx=16, pady=(2, 4))
        _label(row3, "布局", 13, T.TEXT2).pack(side="left")
        self.layout_var = ctk.StringVar(value="tile")
        for value, label in (("tile", "平铺"), ("center", "居中"), ("bottom", "底部")):
            ctk.CTkRadioButton(row3, text=label, value=value, variable=self.layout_var,
                               fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER,
                               font=ctk.CTkFont(family=T.FONT_FAMILY, size=13)).pack(side="left", padx=10)

        ctk.CTkLabel(box, justify="left", anchor="w",
                     text="Excel 水印为透明图层斜穿表格，屏幕与打印均可见；如需编辑表格，先删除该图层即可",
                     text_color=T.TEXT3, font=ctk.CTkFont(family=T.FONT_FAMILY, size=12)).pack(fill="x", padx=16, pady=(2, 14))

    # ── ③ 输出设置 ────────────────────────────────────────
    def _build_output_section(self):
        box = _card(self)
        box.pack(fill="x", padx=16, pady=6)
        _label(box, "输出", 16, bold=True).pack(fill="x", padx=16, pady=(14, 8))

        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=16)
        _label(row, "目录", 13, T.TEXT2).pack(side="left")
        self.out_var = ctk.StringVar()
        ctk.CTkEntry(row, textvariable=self.out_var, width=420, height=34, corner_radius=8,
                     fg_color=T.BG, border_color=T.BORDER, text_color=T.TEXT).pack(side="left", padx=8)
        _secondary_button(row, "浏览…", self._pick_dir, width=90).pack(side="left")

        row2 = ctk.CTkFrame(box, fg_color="transparent")
        row2.pack(fill="x", padx=16, pady=(10, 6))
        _label(row2, "命名", 13, T.TEXT2).pack(side="left")
        self.tpl_var = ctk.StringVar(value="{name}-水印{ext}")
        ctk.CTkEntry(row2, textvariable=self.tpl_var, width=200, height=34, corner_radius=8,
                     fg_color=T.BG, border_color=T.BORDER, text_color=T.TEXT).pack(side="left", padx=8)
        ctk.CTkLabel(row2, text="占位符  {name} · {ext} · {date} · {n}",
                     text_color=T.TEXT3, font=ctk.CTkFont(family=T.FONT_FAMILY, size=12)).pack(side="left", padx=8)
        _secondary_button(row2, "恢复默认", lambda: self.tpl_var.set("{name}-水印{ext}"), width=90).pack(side="right")

        row3 = ctk.CTkFrame(box, fg_color="transparent")
        row3.pack(fill="x", padx=16, pady=(4, 4))
        _label(row3, "名单", 13, T.TEXT2).pack(side="left")
        self.recipients_var = ctk.StringVar(value="")
        ctk.CTkEntry(row3, textvariable=self.recipients_var, width=300, height=34,
                     placeholder_text="可选：CSV 名单", fg_color=T.BG,
                     border_color=T.BORDER, text_color=T.TEXT).pack(side="left", padx=8)
        _secondary_button(row3, "选择 CSV", self._pick_recipients, width=90).pack(side="left")
        _secondary_button(row3, "清除名单", lambda: self.recipients_var.set(""), width=90).pack(side="left", padx=8)
        _label(box, "选择名单后，每人独立副本（ID·接收方·UTC 时间）；追溯清单仅本地保存，勿外发。", 12, T.TEXT3).pack(fill="x", padx=16, pady=(0, 10))

    # ── ④ 状态区 ──────────────────────────────────────────
    def _build_status_section(self):
        box = _card(self)
        box.pack(fill="both", expand=True, padx=16, pady=(6, 16))
        self.progress = ctk.CTkProgressBar(box, height=6, corner_radius=3,
                                           fg_color=T.BG, progress_color=T.ACCENT)
        self.progress.pack(fill="x", padx=16, pady=(16, 4))
        self.progress.set(0)
        self.status_label = _label(box, "就绪", 13, T.TEXT2)
        self.status_label.pack(fill="x", padx=16)

        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack(pady=12)
        self.run_btn = ctk.CTkButton(btns, text="开始处理", width=150, height=38,
                                     corner_radius=8, command=self._run,
                                     fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER,
                                     font=ctk.CTkFont(family=T.FONT_FAMILY, size=14, weight="bold"))
        self.run_btn.pack(side="left", padx=8)
        _secondary_button(btns, "打开输出目录", self._open_out, width=150).pack(side="left", padx=8)

        self.log = ctk.CTkTextbox(box, height=110, fg_color=T.BG, text_color=T.TEXT,
                                  border_color=T.BORDER, border_width=1, corner_radius=8,
                                  font=ctk.CTkFont(family=T.FONT_FAMILY, size=13))
        self.log.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    # ── 执行与队列轮询（业务逻辑） ────────────────────────
    def _run(self):
        try:
            self._run_impl()
        except Exception as e:  # noqa: BLE001 —— 回调异常必须可见，不能静默
            self._log(f"启动处理失败：{e!r}")

    def _run_impl(self):
        if self.working:
            return
        if not self.files:
            self._log("请先添加文件。")
            return
        recipients_csv = self.recipients_var.get().strip()
        out_dir = Path(self.out_var.get()) if self.out_var.get() else None
        if recipients_csv and out_dir is None:
            self._log("名单分发需要选择单独的输出目录。")
            return
        if out_dir is None:
            self._log("未选择输出目录，将输出到各文件所在目录的 watermarked 子目录。")
        try:
            opacity = float(self.opacity_var.get())
            font_size = int(self.size_var.get())
            rotation = int(self.rot_var.get() or 45)
        except ValueError:
            self._log("字号 / 旋转角需为数字。")
            return

        options = build_options(
            {"content": self.text_entry.get() or DEFAULT_TEXT, "font_size": font_size,
             "opacity": opacity, "rotation": rotation, "layout": Layout(self.layout_var.get())},
            out_dir, self.tpl_var.get() or "{name}-水印{ext}")

        self.working = True
        self.run_btn.configure(state="disabled", text="处理中…")
        self.progress.set(0)
        self.log.delete("1.0", "end")
        threading.Thread(target=run_job,
                         args=(list(self.files), options, self.q),
                         kwargs={"progress_cb": True, "recipients_csv": Path(recipients_csv) if recipients_csv else None}, daemon=True).start()

    def _poll_queue(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "progress":
                    done, total = msg[1], msg[2]
                    self.progress.set(done / max(total, 1))
                    self.status_label.configure(text=f"处理中 {done}/{total}")
                elif kind == "manifest":
                    self._log(f"本地追溯清单（勿外发）：{msg[1]}")
                elif kind == "done":
                    results = msg[1]
                    ok = sum(r.success for r in results)
                    self.progress.set(1)
                    self.status_label.configure(text=f"完成  成功 {ok} · 失败 {len(results) - ok}")
                    for r in results:
                        if r.success:
                            self._log(f"✓ {r.input.name} → {r.output}")
                        else:
                            reason = ERROR_TEXT.get(r.error, r.error)
                            self._log(f"✗ {r.input.name}：{reason}")
                    self.run_btn.configure(state="normal", text="开始处理")
                    self.working = False
                elif kind == "error":
                    self._log(f"处理异常：{msg[1]}")
                    self.run_btn.configure(state="normal", text="开始处理")
                    self.working = False
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _log(self, text: str):
        self.log.insert("end", text + "\n")
        self.log.see("end")

    # ── 拖拽 ──────────────────────────────────────────────
    def _enable_drag_drop(self):
        """整窗拖放。CTk 的 __init__ 直接调 tkinter.Tk.__init__（不走 super 链），
        TkinterDnD.Tk 不会自动加载 tkdnd，需显式 require 后再注册拖放目标。"""
        try:
            TkinterDnD.require(self)
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:  # noqa: BLE001 —— tkdnd 加载失败不阻断启动，按钮路径可用
            self._log("拖拽不可用，请用「添加文件 / 添加文件夹」按钮。")

    def _on_drop(self, event):
        """拖入文件/文件夹：文件夹递归扫描，按支持格式过滤，去重后追加。"""
        from watermark_studio.formats import SUPPORTED_EXTENSIONS
        files: list[Path] = []
        skipped = 0
        # splitlist 可正确解析 Windows 带空格路径的 {大括号} 引号形式
        for p in (Path(raw) for raw in self.tk.splitlist(event.data)):
            if p.is_dir():
                files.extend(scan_directory(p))
            elif p.suffix.lower() in SUPPORTED_EXTENSIONS:
                files.append(p)
            else:
                skipped += 1
        if skipped:
            self._log(f"已跳过 {skipped} 个不支持的文件。")
        self._append_files(files)

    # ── 文件操作 ──────────────────────────────────────────
    def _add_files(self):
        from watermark_studio.formats import SUPPORTED_EXTENSIONS
        pats = " ".join(f"*{e}" for e in SUPPORTED_EXTENSIONS)
        doc_pats = "*.pdf *.docx *.dotx *.doc *.xlsx *.xltx *.xls *.pptx *.potx *.ppt *.html *.htm"
        img_pats = "*.jpg *.jpeg *.png *.bmp *.webp *.tiff *.tif *.heic *.heif *.gif"
        paths = filedialog.askopenfilenames(
            filetypes=[("支持格式", f"{pats}"), ("文档", doc_pats), ("图片", img_pats), ("所有文件", "*.*")])
        self._append_files([Path(p) for p in paths])

    def _add_folder(self):
        d = filedialog.askdirectory()
        if d:
            self._append_files(scan_directory(Path(d)))

    def _append_files(self, paths: list[Path]):
        seen = {p for p in self.files}
        for p in paths:
            if p not in seen:
                seen.add(p)
                self.files.append(p)
        self._refresh_list()

    def _clear(self):
        self.files.clear()
        self._refresh_list()

    def _refresh_list(self):
        self.file_list.delete("1.0", "end")
        for p in self.files[:200]:
            self.file_list.insert("end", f"{p.name}  ({p.parent})\n")
        if len(self.files) > 200:
            self.file_list.insert("end", f"… 共 {len(self.files)} 个\n")
        self.count_label.configure(text=f"{len(self.files)} 个文件")

    def _pick_recipients(self):
        path = filedialog.askopenfilename(filetypes=[("CSV 名单", "*.csv")])
        if path:
            self.recipients_var.set(path)

    def _pick_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.out_var.set(d)

    def _open_out(self):
        out = self.out_var.get()
        if out and Path(out).exists():
            import os
            os.startfile(out)  # noqa: S606（Windows 资源管理器）

    def _on_close(self):
        if self.working:
            self._log("处理尚未完成，请等待本地分发结束。")
            return
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps({"output_dir": self.out_var.get()}, ensure_ascii=False))
        self.destroy()


def main() -> int:
    app = App()
    cfg = {}
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text())
        except Exception:
            pass
    if cfg.get("output_dir"):
        app.out_var.set(cfg["output_dir"])
    app.mainloop()
    return 0
