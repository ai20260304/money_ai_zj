from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_PROMPT = (
    "你是A股财经编辑。请基于给定热点，写一段适合头条发布的中文快讯。"
    "要求：\n"
    "1) 产出500字以内，建议300-500字。\n"
    "2) 信息准确、避免夸张、语气专业。\n"
    "3) 明确指出资金关注方向和潜在风险。\n"
    "4) 仅返回JSON：{\"title\":\"\",\"script\":\"\",\"image_caption\":\"\"}。\n"
)


@dataclass
class ModelConfig:
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    temperature: float = 0.6
    timeout_sec: int = 60


@dataclass
class FetchConfig:
    top_n: int = 12


@dataclass
class ImageConfig:
    width: int = 1080
    height: int = 1440
    title_color: str = "#111111"
    text_color: str = "#1d1d1f"
    accent_color: str = "#d93a1d"
    background_top: str = "#fff8e8"
    background_bottom: str = "#f5f7fa"


@dataclass
class AppConfig:
    schedule_times: list[str] = field(default_factory=lambda: ["09:00", "11:30", "15:00"])
    output_dir: str = "output"
    prompt_template: str = DEFAULT_PROMPT
    model: ModelConfig = field(default_factory=ModelConfig)
    fetch: FetchConfig = field(default_factory=FetchConfig)
    image: ImageConfig = field(default_factory=ImageConfig)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        model = ModelConfig(**data.get("model", {}))
        fetch = FetchConfig(**data.get("fetch", {}))
        image = ImageConfig(**data.get("image", {}))
        raw_times = data.get("schedule_times", cls().schedule_times)
        schedule_times = normalize_times(raw_times)
        return cls(
            schedule_times=schedule_times,
            output_dir=str(data.get("output_dir", "output")),
            prompt_template=str(data.get("prompt_template", DEFAULT_PROMPT)),
            model=model,
            fetch=fetch,
            image=image,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_time(value: str) -> str:
    value = value.strip()
    parts = value.split(":")
    if len(parts) != 2:
        raise ValueError(f"时间格式错误: {value}")
    hour = int(parts[0])
    minute = int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"时间超出范围: {value}")
    return f"{hour:02d}:{minute:02d}"


def normalize_times(values: list[str] | str) -> list[str]:
    if isinstance(values, str):
        candidates = [v for v in values.replace("，", ",").split(",") if v.strip()]
    else:
        candidates = [str(v) for v in values if str(v).strip()]
    if not candidates:
        raise ValueError("至少需要一个执行时间")
    parsed = sorted({normalize_time(v) for v in candidates})
    return parsed


def load_config(path: Path) -> AppConfig:
    if not path.exists():
        cfg = AppConfig()
        save_config(path, cfg)
        return cfg
    data = json.loads(path.read_text(encoding="utf-8"))
    return AppConfig.from_dict(data)


def save_config(path: Path, config: AppConfig) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(config.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
