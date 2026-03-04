from __future__ import annotations

import os
import queue
import threading
import traceback
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from core.config import AppConfig, load_config, normalize_times, save_config
from core.scheduler import DailyScheduler
from core.task_runner import RunResult, TaskRunner


class StockHotspotApp(tk.Tk):
    def __init__(self, workspace: Path) -> None:
        super().__init__()
        self.workspace = workspace
        self.config_path = self.workspace / "config.json"
        self.app_cfg: AppConfig = load_config(self.config_path)

        self.scheduler = DailyScheduler(
            times=self.app_cfg.schedule_times,
            task_callback=self._execute_task,
            logger=self._enqueue_log,
        )
        self._task_lock = threading.Lock()
        self._task_running = False
        self._log_queue: queue.Queue[str] = queue.Queue()
        self._result_queue: queue.Queue[RunResult] = queue.Queue()
        self._preview_image_ref = None

        self.title("股市热点自动头条生成器")
        self.geometry("1280x860")
        self.minsize(1100, 760)

        self._build_ui()
        self._load_cfg_to_form()
        self.after(200, self._drain_queues)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(1, weight=1)

        setting = ttk.LabelFrame(self, text="参数配置")
        setting.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=12, pady=12)
        for col in (1, 3):
            setting.columnconfigure(col, weight=1)

        self.base_url_var = tk.StringVar()
        self.api_key_var = tk.StringVar()
        self.model_var = tk.StringVar()
        self.temperature_var = tk.StringVar()
        self.timeout_var = tk.StringVar()
        self.times_var = tk.StringVar()
        self.topn_var = tk.StringVar()
        self.output_var = tk.StringVar()

        fields = [
            ("Base URL", self.base_url_var, 0, 0),
            ("API Key", self.api_key_var, 0, 2),
            ("Model", self.model_var, 1, 0),
            ("Temperature", self.temperature_var, 1, 2),
            ("Timeout(秒)", self.timeout_var, 2, 0),
            ("执行时间(HH:MM,逗号分隔)", self.times_var, 2, 2),
            ("抓取数量", self.topn_var, 3, 0),
            ("输出目录", self.output_var, 3, 2),
        ]
        for text, var, row, col in fields:
            ttk.Label(setting, text=text).grid(row=row, column=col, sticky="w", padx=8, pady=5)
            show = "*" if text == "API Key" else None
            ttk.Entry(setting, textvariable=var, width=42, show=show).grid(
                row=row, column=col + 1, sticky="ew", padx=8, pady=5
            )

        ttk.Label(setting, text="系统提示词").grid(row=4, column=0, sticky="nw", padx=8, pady=5)
        self.prompt_text = ScrolledText(setting, width=90, height=7)
        self.prompt_text.grid(row=4, column=1, columnspan=3, sticky="nsew", padx=8, pady=5)

        button_frame = ttk.Frame(setting)
        button_frame.grid(row=5, column=0, columnspan=4, sticky="ew", padx=8, pady=8)
        for i in range(5):
            button_frame.columnconfigure(i, weight=1)
        ttk.Button(button_frame, text="保存配置", command=self._save_cfg_button).grid(row=0, column=0, sticky="ew", padx=4)
        ttk.Button(button_frame, text="启动定时", command=self._start_scheduler).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(button_frame, text="停止定时", command=self._stop_scheduler).grid(row=0, column=2, sticky="ew", padx=4)
        ttk.Button(button_frame, text="立即执行", command=self._run_now).grid(row=0, column=3, sticky="ew", padx=4)
        ttk.Button(button_frame, text="打开输出目录", command=self._open_output_dir).grid(row=0, column=4, sticky="ew", padx=4)

        log_panel = ttk.LabelFrame(self, text="运行日志")
        log_panel.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        log_panel.columnconfigure(0, weight=1)
        log_panel.rowconfigure(0, weight=1)
        self.log_text = ScrolledText(log_panel, height=24, state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        preview_panel = ttk.LabelFrame(self, text="结果预览")
        preview_panel.grid(row=1, column=1, sticky="nsew", padx=(0, 12), pady=(0, 12))
        preview_panel.columnconfigure(0, weight=1)
        preview_panel.rowconfigure(0, weight=1)
        preview_panel.rowconfigure(1, weight=2)

        self.preview_text = ScrolledText(preview_panel, height=12)
        self.preview_text.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        self.preview_image_label = ttk.Label(preview_panel, text="图片预览将在这里显示")
        self.preview_image_label.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))

    def _load_cfg_to_form(self) -> None:
        self.base_url_var.set(self.app_cfg.model.base_url)
        self.api_key_var.set(self.app_cfg.model.api_key)
        self.model_var.set(self.app_cfg.model.model)
        self.temperature_var.set(str(self.app_cfg.model.temperature))
        self.timeout_var.set(str(self.app_cfg.model.timeout_sec))
        self.times_var.set(",".join(self.app_cfg.schedule_times))
        self.topn_var.set(str(self.app_cfg.fetch.top_n))
        self.output_var.set(self.app_cfg.output_dir)
        self.prompt_text.delete("1.0", tk.END)
        self.prompt_text.insert("1.0", self.app_cfg.prompt_template)

    def _collect_cfg_from_form(self) -> AppConfig:
        cfg = AppConfig.from_dict(self.app_cfg.to_dict())
        cfg.model.base_url = self.base_url_var.get().strip()
        cfg.model.api_key = self.api_key_var.get().strip()
        cfg.model.model = self.model_var.get().strip()
        cfg.model.temperature = float(self.temperature_var.get().strip())
        cfg.model.timeout_sec = int(self.timeout_var.get().strip())
        cfg.schedule_times = normalize_times(self.times_var.get().strip())
        cfg.fetch.top_n = max(3, int(self.topn_var.get().strip()))
        cfg.output_dir = self.output_var.get().strip() or "output"
        cfg.prompt_template = self.prompt_text.get("1.0", tk.END).strip()
        return cfg

    def _save_cfg_from_form(self) -> None:
        self.app_cfg = self._collect_cfg_from_form()
        save_config(self.config_path, self.app_cfg)
        if self.scheduler:
            self.scheduler.update_times(self.app_cfg.schedule_times)
        self._enqueue_log("配置已保存")

    def _save_cfg_button(self) -> None:
        try:
            self._save_cfg_from_form()
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc))

    def _start_scheduler(self) -> None:
        try:
            self._save_cfg_from_form()
            self.scheduler.start()
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))

    def _stop_scheduler(self) -> None:
        self.scheduler.stop()

    def _run_now(self) -> None:
        try:
            self._save_cfg_from_form()
            self._execute_task("manual")
        except Exception as exc:
            messagebox.showerror("执行失败", str(exc))

    def _execute_task(self, trigger: str) -> None:
        with self._task_lock:
            if self._task_running:
                self._enqueue_log("已有任务在运行，本次触发跳过")
                return
            self._task_running = True
        worker = threading.Thread(target=self._task_worker, args=(trigger,), daemon=True)
        worker.start()

    def _task_worker(self, trigger: str) -> None:
        try:
            runner = TaskRunner(config=self.app_cfg, workspace=self.workspace, logger=self._enqueue_log)
            result = runner.run(trigger)
            self._result_queue.put(result)
        except Exception as exc:
            self._enqueue_log(f"任务执行失败: {exc}")
            self._enqueue_log(traceback.format_exc())
        finally:
            with self._task_lock:
                self._task_running = False

    def _enqueue_log(self, message: str) -> None:
        self._log_queue.put(message)

    def _drain_queues(self) -> None:
        while not self._log_queue.empty():
            line = self._log_queue.get()
            self.log_text.configure(state="normal")
            self.log_text.insert(tk.END, line + "\n")
            self.log_text.see(tk.END)
            self.log_text.configure(state="disabled")

        while not self._result_queue.empty():
            result = self._result_queue.get()
            self._show_result(result)

        self.after(250, self._drain_queues)

    def _show_result(self, result: RunResult) -> None:
        self.preview_text.delete("1.0", tk.END)
        preview = (
            f"触发方式: {result.trigger}\n"
            f"时间: {result.timestamp.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            f"标题: {result.post.title}\n\n"
            f"正文:\n{result.post.script}\n\n"
            f"配图文案: {result.post.image_caption}\n\n"
            f"文本文件: {result.text_path}\n"
            f"JSON文件: {result.json_path}\n"
            f"图片文件: {result.image_path or '未生成'}\n"
        )
        self.preview_text.insert("1.0", preview)
        self._show_preview_image(result.image_path)

    def _show_preview_image(self, image_path: Path | None) -> None:
        if not image_path or not image_path.exists():
            self.preview_image_label.configure(text="暂无图片预览")
            self.preview_image_label.image = None
            self._preview_image_ref = None
            return
        try:
            from PIL import Image, ImageTk
        except Exception:
            self.preview_image_label.configure(text=f"图片已生成: {image_path}")
            self.preview_image_label.image = None
            self._preview_image_ref = None
            return

        image = Image.open(image_path)
        image.thumbnail((470, 580))
        tk_img = ImageTk.PhotoImage(image)
        self.preview_image_label.configure(image=tk_img, text="")
        self.preview_image_label.image = tk_img
        self._preview_image_ref = tk_img

    def _open_output_dir(self) -> None:
        target = (self.workspace / self.output_var.get().strip()).resolve()
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(str(target))

    def _on_close(self) -> None:
        self.scheduler.stop()
        self.destroy()


def main() -> None:
    app = StockHotspotApp(Path.cwd())
    app.mainloop()


if __name__ == "__main__":
    main()
