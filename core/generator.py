from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

from .fetcher import Hotspot
from .model_client import OpenAICompatibleClient


@dataclass
class GeneratedPost:
    title: str
    script: str
    image_caption: str


def generate_post(
    hotspots: list[Hotspot],
    now: datetime,
    prompt_template: str,
    model_client: OpenAICompatibleClient | None = None,
) -> GeneratedPost:
    if model_client is not None:
        try:
            return _generate_with_model(hotspots, now, prompt_template, model_client)
        except Exception:
            pass
    return _generate_fallback(hotspots, now)


def _generate_with_model(
    hotspots: list[Hotspot],
    now: datetime,
    prompt_template: str,
    model_client: OpenAICompatibleClient,
) -> GeneratedPost:
    hotspot_text = _format_hotspots(hotspots)
    user_prompt = (
        f"时间：{now.strftime('%Y-%m-%d %H:%M')}\n"
        "热点列表：\n"
        f"{hotspot_text}\n"
        "请按要求输出JSON。"
    )
    raw = model_client.chat(prompt_template, user_prompt)
    data = _extract_json(raw)
    title = _normalize_text(str(data.get("title", "A股盘中热点追踪")), max_len=28)
    script = _ensure_script_length(str(data.get("script", "")))
    image_caption = _normalize_text(str(data.get("image_caption", "资金动向与板块热度速览")), max_len=34)
    if not script:
        raise RuntimeError("模型内容为空")
    return GeneratedPost(title=title, script=script, image_caption=image_caption)


def _generate_fallback(hotspots: list[Hotspot], now: datetime) -> GeneratedPost:
    top_names = "、".join([h.title.split(" ")[0] for h in hotspots[:3]]) or "市场主线"
    digest = "；".join([_brief(h.summary, 22) for h in hotspots[:3]])
    script = (
        f"{now.strftime('%H:%M')}盘面观察：{top_names}活跃。{digest}。"
        "短线情绪回暖但分化明显，建议控制仓位，优先跟踪业绩与资金共振方向。"
    )
    script = _ensure_script_length(script)
    return GeneratedPost(
        title="A股热点快讯",
        script=script,
        image_caption="盘中热点与资金方向",
    )


def _extract_json(text: str) -> dict:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("未找到JSON结构")
    return json.loads(match.group(0))


def _format_hotspots(hotspots: Iterable[Hotspot]) -> str:
    lines = []
    for i, item in enumerate(hotspots, start=1):
        lines.append(f"{i}. {item.title} | {item.summary} | 来源:{item.source}")
    return "\n".join(lines)


def _normalize_text(text: str, max_len: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_len:
        return text
    return text[:max_len]


def _ensure_script_length(text: str, max_len: int = 500) -> str:
    text = re.sub(r"\s+", "", text)
    if len(text) > max_len:
        return text[:max_len]
    return text


def _brief(text: str, max_len: int) -> str:
    text = re.sub(r"\s+", "", text)
    if len(text) <= max_len:
        return text
    return text[:max_len]
