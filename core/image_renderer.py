from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .config import ImageConfig
from .fetcher import Hotspot
from .generator import GeneratedPost


@dataclass
class RenderResult:
    image_path: Path | None
    error: str = ""


def render_post_image(
    output_path: Path,
    post: GeneratedPost,
    hotspots: Iterable[Hotspot],
    cfg: ImageConfig,
) -> RenderResult:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as exc:  # pragma: no cover
        return RenderResult(image_path=None, error=f"Pillow不可用: {exc}")

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        image = Image.new("RGB", (cfg.width, cfg.height), cfg.background_bottom)
        draw = ImageDraw.Draw(image)
        _draw_gradient(draw, cfg.width, cfg.height, cfg.background_top, cfg.background_bottom)

        title_font = _load_font(64)
        body_font = _load_font(41)
        tag_font = _load_font(35)

        y = 120
        draw.text((80, y), post.title, fill=cfg.title_color, font=title_font)
        y += 120
        script_lines = _wrap_text(draw, post.script, body_font, cfg.width - 160)
        for line in script_lines:
            draw.text((80, y), line, fill=cfg.text_color, font=body_font)
            y += 58

        y += 30
        draw.text((80, y), "今日热点", fill=cfg.accent_color, font=tag_font)
        y += 66
        for item in list(hotspots)[:5]:
            text = f"• {item.title}"
            draw.text((80, y), text, fill=cfg.text_color, font=tag_font)
            y += 54

        draw.text((80, cfg.height - 100), post.image_caption, fill=cfg.accent_color, font=tag_font)
        image.save(output_path)
        return RenderResult(image_path=output_path)
    except Exception as exc:  # pragma: no cover
        return RenderResult(image_path=None, error=str(exc))


def _draw_gradient(draw, width: int, height: int, top_color: str, bottom_color: str) -> None:
    top = _hex_to_rgb(top_color)
    bottom = _hex_to_rgb(bottom_color)
    for y in range(height):
        t = y / max(1, height - 1)
        color = (
            int(top[0] * (1 - t) + bottom[0] * t),
            int(top[1] * (1 - t) + bottom[1] * t),
            int(top[2] * (1 - t) + bottom[2] * t),
        )
        draw.line([(0, y), (width, y)], fill=color)


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        return (255, 255, 255)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def _load_font(size: int):
    from PIL import ImageFont

    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
    ]
    for font_path in candidates:
        path = Path(font_path)
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _wrap_text(draw, text: str, font, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for char in text:
        trial = current + char
        bbox = draw.textbbox((0, 0), trial, font=font)
        width = bbox[2] - bbox[0]
        if width <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines

