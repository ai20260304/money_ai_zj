from __future__ import annotations


CATEGORY_LABELS = {
    "stock": "股市",
    "sports": "体育",
    "ai": "AI热点",
    "webnovel": "最热网文",
}

DEFAULT_CATEGORIES = list(CATEGORY_LABELS.keys())


def get_category_label(category: str) -> str:
    return CATEGORY_LABELS.get(category, category)


def normalize_category(category: str) -> str:
    category = str(category).strip().lower()
    if category not in CATEGORY_LABELS:
        raise ValueError(f"不支持的类目: {category}")
    return category


def normalize_categories(values: list[str] | str) -> list[str]:
    if isinstance(values, str):
        values = [v for v in values.replace("，", ",").split(",") if v.strip()]
    parsed: list[str] = []
    for value in values:
        cat = normalize_category(value)
        if cat not in parsed:
            parsed.append(cat)
    if not parsed:
        raise ValueError("至少启用一个类目")
    return parsed

