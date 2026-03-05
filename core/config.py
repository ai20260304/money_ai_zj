from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .categories import DEFAULT_CATEGORIES, normalize_categories, normalize_category


DEFAULT_PROMPT = (
    "你是全媒体资讯编辑。你会收到类目（股市/体育/AI热点/最热网文）、时段标签和热点数据。"
    "请据此生成可直接发布的图文文章。"
    "要求：\n"
    "1) 输出结构固定为：标题版、正文、标签（程序侧分别写入 title/script/tags）。\n"
    "2) 正文500字以内，突出“重要资讯”，信息密度高。\n"
    "3) 内容结构清晰，至少覆盖：核心事件、市场影响、风险提示。\n"
    "4) 语言专业克制，不使用夸张词，不给确定性收益承诺。\n"
    "5) 股市早盘（9:00前）标题格式参考“MM.DD 早盘｜...”，正文偏策略提示，标签示例：#A股 #早盘策略 #今日股市 #两会行情。\n"
    "6) 仅返回JSON：{\"title\":\"\",\"script\":\"\",\"tags\":[\"#标签1\"],\"image_caption\":\"\"}。\n"
)


@dataclass
class ModelConfig:
    base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    api_key: str = ""
    model: str = "glm-4-plus"
    temperature: float = 0.6
    timeout_sec: int = 90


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
    categories_enabled: list[str] = field(default_factory=lambda: DEFAULT_CATEGORIES.copy())
    manual_category: str = "stock"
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
        categories_enabled = normalize_categories(data.get("categories_enabled", DEFAULT_CATEGORIES))
        manual_category = normalize_category(data.get("manual_category", "stock"))
        if manual_category not in categories_enabled:
            manual_category = categories_enabled[0]
        return cls(
            schedule_times=schedule_times,
            categories_enabled=categories_enabled,
            manual_category=manual_category,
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
