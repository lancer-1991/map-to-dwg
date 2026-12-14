import contextlib
import io
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tkinterdnd2 import DND_FILES, TkinterDnD

import converter


APP_TITLE = "图片转 CAD（纯本地版）"
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


class CadConverterApp:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.source = tk.StringVar()
        self.output = tk.StringVar()
        self.status = tk.StringVar(value="请选择或拖入一张地图图片")
        self._build_ui()
        self.root.after(120, self._poll_events)

    def _build_ui(self):
        self.root.title(APP_TITLE)
        self.root.geometry("720x520")
        self.root.minsize(660, 480)
        self.root.configure(bg="#f3f4f6")

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("Microsoft YaHei UI", 11), padding=9)
        style.configure("Accent.TButton", font=("Microsoft YaHei UI", 12, "bold"),
                        foreground="white", background="#2563eb", padding=12)
        style.map("Accent.TButton", background=[("active", "#1d4ed8"), ("disabled", "#93c5fd")])

        outer = tk.Frame(self.root, bg="#f3f4f6", padx=30, pady=24)
        outer.pack(fill="both", expand=True)
        tk.Label(outer, text="图片转 CAD", bg="#f3f4f6", fg="#111827",
                 font=("Microsoft YaHei UI", 24, "bold")).pack(anchor="w")
        tk.Label(outer, text="固定颜色识别 · 高精度分层 · 全程本地运行",
                 bg="#f3f4f6", fg="#6b7280", font=("Microsoft YaHei UI", 10)).pack(anchor="w", pady=(2, 18))

        self.drop = tk.Frame(outer, bg="white", highlightbackground="#93c5fd",
                             highlightthickness=2, height=145)
        self.drop.pack(fill="x")
        self.drop.pack_propagate(False)
        self.drop.drop_target_register(DND_FILES)
        self.drop.dnd_bind("<<Drop>>", self._on_drop)
        label = tk.Label(self.drop, text="把地图图片拖到这里\n\n或点击选择图片",
                         bg="white", fg="#374151", cursor="hand2",
                         font=("Microsoft YaHei UI", 12))
        label.pack(fill="both", expand=True)
        label.bind("<Button-1>", lambda _e: self._choose_source())

        form = tk.Frame(outer, bg="#f3f4f6")
        form.pack(fill="x", pady=(18, 0))
        self._row(form, "输入图片", self.source, self._choose_source, "选择")
        self._row(form, "输出 CAD", self.output, self._choose_output, "另存为")

        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(18, 8))
        tk.Label(outer, textvariable=self.status, bg="#f3f4f6", fg="#4b5563",
                 font=("Microsoft YaHei UI", 10)).pack(anchor="w")

        self.convert_btn = ttk.Button(outer, text="生成 CAD", style="Accent.TButton",
                                      command=self._start)
        self.convert_btn.pack(fill="x", pady=(18, 0))
        tk.Label(outer, text="需要本机安装并启动 AutoCAD；支持 PNG、JPG、BMP、TIFF、WebP。",
                 bg="#f3f4f6", fg="#9ca3af", font=("Microsoft YaHei UI", 9)).pack(pady=(12, 0))

    def _row(self, parent, title, variable, command, button_text):
        row = tk.Frame(parent, bg="#f3f4f6")
        row.pack(fill="x", pady=5)
        tk.Label(row, text=title, width=9, anchor="w", bg="#f3f4f6", fg="#374151",
                 font=("Microsoft YaHei UI", 10)).pack(side="left")
        ttk.Entry(row, textvariable=variable, font=("Microsoft YaHei UI", 10)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row, text=button_text, command=command).pack(side="right")

    def _choose_source(self):
        path = filedialog.askopenfilename(title="选择地图图片", filetypes=[
            ("地图图片", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp"), ("所有文件", "*.*")])
        if path:
            self._set_source(path)

    def _on_drop(self, event):
        paths = self.root.tk.splitlist(event.data)
        if paths:
            self._set_source(paths[0])

    def _set_source(self, path):
        source = Path(path)
        self.source.set(str(source))
        self.output.set(str(source.with_name(source.stem + "_高精度地图.dwg")))
        self.status.set("已选择图片，可以开始转换")

    def _choose_output(self):
        initial = self.output.get() or "高精度地图.dwg"
        path = filedialog.asksaveasfilename(title="保存 CAD", defaultextension=".dwg",
                                            initialfile=Path(initial).name,
                                            filetypes=[("AutoCAD 图纸", "*.dwg")])
        if path:
            self.output.set(path)

    def _start(self):
        source = Path(self.source.get().strip())
        output = Path(self.output.get().strip())
        if not source.is_file() or source.suffix.lower() not in IMAGE_TYPES:
            messagebox.showerror(APP_TITLE, "请选择有效的地图图片。")
            return
        if not output.name:
            messagebox.showerror(APP_TITLE, "请选择输出文件。")
            return
        if output.suffix.lower() != ".dwg":
            output = output.with_suffix(".dwg")
            self.output.set(str(output))
        if output.exists():
            messagebox.showerror(APP_TITLE, "文件已存在，请另选新文件名。")
            return
        self.convert_btn.state(["disabled"])
        self.progress.start(12)
        self.status.set("正在识别轮廓并生成矢量数据…")
        threading.Thread(target=self._convert, args=(source, output), daemon=True).start()

    def _convert(self, source, output):
        old_argv = sys.argv[:]
        capture = io.StringIO()
        try:
            sys.argv = ["converter", str(source), str(output)]
            with contextlib.redirect_stdout(capture):
                converter.main()
            ps1 = output.parent / ".cad-map-high-detail" / f"run_{output.stem}.ps1"
            self.events.put(("status", "矢量数据已生成，正在调用 AutoCAD 绘制…"))
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)],
                capture_output=True, text=True, timeout=360, creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode:
                raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "AutoCAD 绘制失败")
            self._save_and_verify(output)
            self.events.put(("done", str(output), capture.getvalue()))
        except Exception as exc:
            self.events.put(("error", str(exc)))
        finally:
            sys.argv = old_argv

    def _save_and_verify(self, output):
        escaped = str(output).replace("'", "''")
        command = (
            "$a=[Runtime.InteropServices.Marshal]::GetActiveObject('AutoCAD.Application');"
            f"$p='{escaped}';$d=$a.Documents|Where-Object {{$_.FullName -eq $p}}|Select-Object -First 1;"
            "if(-not $d){throw '找不到目标图纸'};"
            "if([double]$d.GetVariable('USERR1') -ne 1.0){throw 'AutoCAD 绘制未完整完成'};$d.Save();"
            "if($d.ReadOnly){throw '生成的图纸为只读'};if(-not $d.Saved){throw '图纸尚未保存'}"
        )
        result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                                capture_output=True, text=True, timeout=60,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "无法确认 AutoCAD 保存状态")

    def _poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "status":
                    self.status.set(event[1])
                elif event[0] == "done":
                    self._finish()
                    self.status.set("转换完成，图纸已保存并在 AutoCAD 中打开")
                    messagebox.showinfo(APP_TITLE, f"转换完成！\n\n文件已保存到：\n{event[1]}")
                elif event[0] == "error":
                    self._finish()
                    self.status.set("转换失败，请检查 AutoCAD 是否已启动")
                    messagebox.showerror(APP_TITLE, "转换失败：\n\n" + event[1])
        except queue.Empty:
            pass
        self.root.after(120, self._poll_events)

    def _finish(self):
        self.progress.stop()
        self.convert_btn.state(["!disabled"])


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    CadConverterApp(root)
    root.mainloop()
