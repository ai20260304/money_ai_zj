from __future__ import annotations

import traceback
from collections import deque
from pathlib import Path
from threading import Lock, Thread
from typing import Any

from core.config import AppConfig, load_config, save_config
from core.scheduler import DailyScheduler
from core.task_runner import RunResult, TaskRunner


class HotspotService:
    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self.config_path = self.workspace / "config.json"
        self.config = load_config(self.config_path)
        self.logs: deque[str] = deque(maxlen=1000)
        self.latest_result: RunResult | None = None
        self._task_lock = Lock()
        self._task_running = False
        self.scheduler = DailyScheduler(
            times=self.config.schedule_times,
            task_callback=self._handle_schedule_trigger,
            logger=self.log,
        )

    @property
    def is_task_running(self) -> bool:
        return self._task_running

    def log(self, message: str) -> None:
        self.logs.append(message)

    def get_logs(self, limit: int = 200) -> list[str]:
        limit = max(1, min(limit, 1000))
        return list(self.logs)[-limit:]

    def get_config(self) -> dict[str, Any]:
        return self.config.to_dict()

    def update_config(self, raw_config: dict[str, Any]) -> dict[str, Any]:
        new_cfg = AppConfig.from_dict(raw_config)
        save_config(self.config_path, new_cfg)
        self.config = new_cfg
        self.scheduler.update_times(self.config.schedule_times)
        self.log("配置已更新")
        return self.get_config()

    def get_status(self) -> dict[str, Any]:
        return {
            "scheduler_running": self.scheduler.is_running,
            "task_running": self.is_task_running,
            "schedule_times": self.config.schedule_times,
            "latest_result": self._serialize_result(self.latest_result),
        }

    def start_scheduler(self) -> dict[str, Any]:
        self.scheduler.start()
        return self.get_status()

    def stop_scheduler(self) -> dict[str, Any]:
        self.scheduler.stop()
        return self.get_status()

    def run_now(self) -> dict[str, Any]:
        result = self._run_sync("manual")
        return self._serialize_result(result)

    def _run_sync(self, trigger: str) -> RunResult:
        with self._task_lock:
            if self._task_running:
                raise RuntimeError("已有任务在运行，请稍后再试")
            self._task_running = True
        try:
            runner = TaskRunner(config=self.config, workspace=self.workspace, logger=self.log)
            result = runner.run(trigger)
            self.latest_result = result
            return result
        finally:
            with self._task_lock:
                self._task_running = False

    def _run_async(self, trigger: str) -> None:
        def worker() -> None:
            try:
                self._run_sync(trigger)
            except Exception as exc:
                self.log(f"任务执行失败: {exc}")
                self.log(traceback.format_exc())

        thread = Thread(target=worker, daemon=True)
        thread.start()

    def _handle_schedule_trigger(self, trigger: str) -> None:
        if self.is_task_running:
            self.log("任务仍在运行，本次定时触发跳过")
            return
        self._run_async(trigger)

    @staticmethod
    def _serialize_result(result: RunResult | None) -> dict[str, Any] | None:
        if result is None:
            return None
        return {
            "timestamp": result.timestamp.isoformat(),
            "trigger": result.trigger,
            "title": result.post.title,
            "script": result.post.script,
            "image_caption": result.post.image_caption,
            "text_path": str(result.text_path),
            "json_path": str(result.json_path),
            "image_path": str(result.image_path) if result.image_path else "",
            "image_error": result.image_error,
            "hotspots": [h.__dict__ for h in result.hotspots],
        }

