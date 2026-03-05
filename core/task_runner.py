from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from .categories import get_category_label, normalize_category
from .config import AppConfig
from .fetcher import Hotspot, fetch_hotspots_by_category
from .generator import GeneratedPost, generate_post
from .image_renderer import RenderResult, render_post_image
from .model_client import ChatRequest, OpenAICompatibleClient


Logger = Callable[[str], None]


@dataclass
class RunResult:
    timestamp: datetime
    trigger: str
    category: str
    category_label: str
    post: GeneratedPost
    hotspots: list[Hotspot]
    text_path: Path
    json_path: Path
    image_path: Path | None
    image_error: str = ""


class TaskRunner:
    def __init__(self, config: AppConfig, workspace: Path, logger: Logger) -> None:
        self.config = config
        self.workspace = workspace
        self.logger = logger

    def run(self, trigger: str, category: str = "stock") -> RunResult:
        category = normalize_category(category)
        category_label = get_category_label(category)
        now = datetime.now()
        self.logger(f"[{now.strftime('%H:%M:%S')}] 任务开始，类目: {category_label}，触发方式: {trigger}")

        hotspots = self._fetch_hotspots(category)
        model_client = self._create_model_client()
        post = generate_post(
            hotspots=hotspots,
            now=now,
            trigger=trigger,
            category=category,
            prompt_template=self.config.prompt_template,
            model_client=model_client,
        )

        out_dir = (self.workspace / self.config.output_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = now.strftime("%Y%m%d_%H%M%S")
        text_path = out_dir / f"{stamp}_{category}_headline.txt"
        json_path = out_dir / f"{stamp}_{category}_headline.json"
        image_path = out_dir / f"{stamp}_{category}_headline.png"

        text_path.write_text(
            "标题版：\n"
            f"{post.title}\n\n"
            "正文：\n"
            f"{post.script}\n\n"
            "标签：\n"
            f"{' '.join(post.tags)}\n\n"
            f"配图文案：{post.image_caption}\n",
            encoding="utf-8",
        )
        json_path.write_text(
            json.dumps(
                {
                    "timestamp": now.isoformat(),
                    "trigger": trigger,
                    "category": category,
                    "category_label": category_label,
                    "title": post.title,
                    "script": post.script,
                    "tags": post.tags,
                    "image_caption": post.image_caption,
                    "hotspots": [h.__dict__ for h in hotspots],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        render_result: RenderResult = render_post_image(
            image_path,
            post,
            hotspots,
            self.config.image,
        )
        if render_result.image_path:
            self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] 图片已生成: {render_result.image_path}")
        else:
            self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] 图片生成失败: {render_result.error}")

        self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] 文案已保存: {text_path}")
        return RunResult(
            timestamp=now,
            trigger=trigger,
            category=category,
            category_label=category_label,
            post=post,
            hotspots=hotspots,
            text_path=text_path,
            json_path=json_path,
            image_path=render_result.image_path,
            image_error=render_result.error,
        )

    def _fetch_hotspots(self, category: str) -> list[Hotspot]:
        category_label = get_category_label(category)
        try:
            hotspots = fetch_hotspots_by_category(
                category=category,
                limit=self.config.fetch.top_n,
                timeout_sec=12,
            )
            self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] {category_label}已抓取热点数量: {len(hotspots)}")
            return hotspots
        except Exception as exc:
            self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] {category_label}实时抓取失败，使用降级文案: {exc}")
            return [
                Hotspot(
                    title=f"{category_label}热点暂不可用",
                    summary="网络异常或数据接口限流，建议稍后重试并核对本地网络。",
                    source="系统降级",
                )
            ]

    def _create_model_client(self) -> OpenAICompatibleClient | None:
        if not self.config.model.api_key.strip():
            self.logger(f"[{datetime.now().strftime('%H:%M:%S')}] 未配置模型Key，使用内置生成策略")
            return None
        req = ChatRequest(
            model=self.config.model.model,
            base_url=self.config.model.base_url,
            api_key=self.config.model.api_key,
            temperature=self.config.model.temperature,
            timeout_sec=self.config.model.timeout_sec,
        )
        return OpenAICompatibleClient(req)
