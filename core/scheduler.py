from __future__ import annotations

import threading
import time
from datetime import date, datetime
from typing import Callable


class DailyScheduler:
    def __init__(self, times: list[str], task_callback: Callable[[str], None], logger: Callable[[str], None]) -> None:
        self.times = sorted(set(times))
        self.task_callback = task_callback
        self.logger = logger
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_run: dict[str, date] = {}

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] 定时器已启动: {', '.join(self.times)}")

    def stop(self) -> None:
        if not self.is_running:
            return
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)
        self._thread = None
        self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] 定时器已停止")

    def update_times(self, times: list[str]) -> None:
        self.times = sorted(set(times))
        self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] 定时任务时间更新为: {', '.join(self.times)}")

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            now = datetime.now()
            hhmm = now.strftime("%H:%M")
            today = now.date()
            if hhmm in self.times and self._last_run.get(hhmm) != today:
                self._last_run[hhmm] = today
                trigger = f"schedule:{hhmm}"
                self.task_callback(trigger)
            time.sleep(5)

