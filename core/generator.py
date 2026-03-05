from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

from .categories import get_category_label
from .fetcher import Hotspot
from .model_client import OpenAICompatibleClient


@dataclass
class GeneratedPost:
    title: str
    script: str
    tags: list[str]
    image_caption: str


def generate_post(
    hotspots: list[Hotspot],
    now: datetime,
    trigger: str,
    category: str,
    prompt_template: str,
    model_client: OpenAICompatibleClient | None = None,
) -> GeneratedPost:
    slot_time, stage_label = resolve_stage(now, trigger, category)
    category_label = get_category_label(category)
    if model_client is not None:
        try:
            return _generate_with_model(
                hotspots=hotspots,
                now=now,
                slot_time=slot_time,
                stage_label=stage_label,
                category_label=category_label,
                prompt_template=prompt_template,
                model_client=model_client,
            )
        except Exception:
            pass
    return _generate_fallback(hotspots, now, stage_label, category_label)


def _generate_with_model(
    hotspots: list[Hotspot],
    now: datetime,
    slot_time: str,
    stage_label: str,
    category_label: str,
    prompt_template: str,
    model_client: OpenAICompatibleClient,
) -> GeneratedPost:
    hotspot_text = _format_hotspots(hotspots)
    user_prompt = (
        f"类目：{category_label}\n"
        f"时段标签：{stage_label}\n"
        f"目标时段：{slot_time}\n"
        f"时间：{now.strftime('%Y-%m-%d %H:%M')}\n"
        "热点列表：\n"
        f"{hotspot_text}\n"
        "请写成可直接发布的图文文章，正文500字以内，突出“重要资讯”。\n"
        "请按要求输出JSON。"
    )
    raw = model_client.chat(prompt_template, user_prompt)
    data = _extract_json(raw)
    title = _normalize_text(str(data.get("title", _default_title(now, category_label, stage_label))), max_len=60)
    script = _ensure_script_length(str(data.get("script", "")))
    tags = _normalize_tags(data.get("tags"), category_label, stage_label)
    image_caption = _normalize_text(str(data.get("image_caption", f"{category_label}{stage_label}图文速览")), max_len=34)
    if not script:
        raise RuntimeError("模型内容为空")
    return GeneratedPost(title=title, script=script, tags=tags, image_caption=image_caption)


def _generate_fallback(hotspots: list[Hotspot], now: datetime, stage_label: str, category_label: str) -> GeneratedPost:
    top_names = "、".join([h.title.split(" ")[0] for h in hotspots[:3]]) or "市场主线"
    digest = "；".join([_brief(h.summary, 22) for h in hotspots[:3]])
    if category_label == "股市" and stage_label == "盘前重要资讯":
        title = f"{now.strftime('%m.%d')} 早盘｜两会窗口 + 外围回暖，A 股弱修复，只做 T 不追高"
        script = (
            f"隔夜美股反弹、日韩企稳，A 股今日迎来情绪修复窗口。"
            f"沪指支撑 4040，压力 4120。主线聚焦{top_names}，油气板块分化。"
            f"要点跟踪：{digest}。策略：反弹不追、回踩低吸，冲高分批落袋，严控仓位。"
        )
        tags = ["#A股", "#早盘策略", "#今日股市", "#两会行情"]
    elif category_label == "股市" and stage_label == "盘中重要资讯":
        title = _default_title(now, category_label, stage_label)
        script = (
            f"【{stage_label}】{now.strftime('%H:%M')}盘中观察：{top_names}活跃。"
            f"重点动态：{digest}。当前市场呈现结构轮动特征，情绪修复与兑现压力并存。"
            "操作上建议围绕成交额持续放大的细分方向进行跟踪，优先考虑基本面和资金面共振标的。"
            "对于短线快速拉升个股，需警惕冲高回落风险，严格执行止盈止损。"
        )
        tags = ["#A股", "#盘中观察", "#热点追踪", "#交易策略"]
    elif category_label == "股市":
        title = _default_title(now, category_label, stage_label)
        script = (
            f"【{stage_label}】{now.strftime('%H:%M')}收盘整理：{top_names}为今日关键焦点。"
            f"主要线索：{digest}。盘后复盘显示，主线板块内部出现明显分化，资金更集中在业绩确定性较高方向。"
            "明日策略可围绕强势分支与低位补涨两条路径展开，同时关注政策消息和海外市场波动对情绪的传导。"
            "建议继续控制总体仓位，保持交易节奏稳定。"
        )
        tags = ["#A股", "#盘后复盘", "#市场热点", "#明日策略"]
    else:
        title = _default_title(now, category_label, stage_label)
        script = (
            f"【{category_label}{stage_label}】{now.strftime('%H:%M')}焦点追踪：{top_names}。"
            f"关键信息：{digest}。结合当前舆情热度与传播走势，热点事件仍在快速发酵。"
            "建议重点关注事件后续进展、观点分歧与平台热度迁移，优先提炼可验证信息，避免情绪化解读。"
            "在内容发布上可采用“核心事件+影响分析+风险提醒”的三段式结构，提升可读性与传播效率。"
        )
        tags = _default_tags(category_label, stage_label)
    script = _ensure_script_length(script)
    return GeneratedPost(
        title=title,
        script=script,
        tags=tags,
        image_caption=f"{category_label}{stage_label}图文解读",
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


def _normalize_tags(value: object, category_label: str, stage_label: str) -> list[str]:
    if isinstance(value, list):
        raw_items = [str(v).strip() for v in value if str(v).strip()]
    elif isinstance(value, str):
        raw_items = [v.strip() for v in re.split(r"[,\s]+", value) if v.strip()]
    else:
        raw_items = []
    cleaned: list[str] = []
    for item in raw_items:
        if not item.startswith("#"):
            item = "#" + item.lstrip("#")
        if item not in cleaned:
            cleaned.append(item)
    if cleaned:
        return cleaned[:6]
    return _default_tags(category_label, stage_label)


def _default_tags(category_label: str, stage_label: str) -> list[str]:
    if category_label == "股市":
        if stage_label == "盘前重要资讯":
            return ["#A股", "#早盘策略", "#今日股市", "#两会行情"]
        if stage_label == "盘中重要资讯":
            return ["#A股", "#盘中观察", "#热点追踪", "#交易策略"]
        return ["#A股", "#盘后复盘", "#市场热点", "#明日策略"]
    return [f"#{category_label}", f"#{stage_label}", "#热点资讯", "#图文解读"]


def _default_title(now: datetime, category_label: str, stage_label: str) -> str:
    stage_map = {
        "盘前重要资讯": "早盘",
        "盘中重要资讯": "盘中",
        "盘后重要资讯": "盘后",
        "早间重要资讯": "早间",
        "午间重要资讯": "午间",
        "晚间重要资讯": "晚间",
    }
    stage = stage_map.get(stage_label, stage_label)
    return f"{now.strftime('%m.%d')} {stage}｜{category_label}重要资讯速递"


def _brief(text: str, max_len: int) -> str:
    text = re.sub(r"\s+", "", text)
    if len(text) <= max_len:
        return text
    return text[:max_len]


def resolve_stage(now: datetime, trigger: str, category: str) -> tuple[str, str]:
    if category == "stock":
        mapping = {
            "09:00": "盘前重要资讯",
            "11:30": "盘中重要资讯",
            "15:00": "盘后重要资讯",
        }
    else:
        mapping = {
            "09:00": "早间重要资讯",
            "11:30": "午间重要资讯",
            "15:00": "晚间重要资讯",
        }
    slot_time = now.strftime("%H:%M")
    if trigger.startswith("schedule:"):
        slot_time = trigger.split(":", 1)[1]
    elif re.fullmatch(r"\d{2}:\d{2}", trigger):
        slot_time = trigger

    if slot_time in mapping:
        return slot_time, mapping[slot_time]

    hour, minute = map(int, slot_time.split(":"))
    total = hour * 60 + minute
    if total < 9 * 60 + 30:
        return slot_time, mapping["09:00"]
    if total < 15 * 60:
        return slot_time, mapping["11:30"]
    return slot_time, mapping["15:00"]
