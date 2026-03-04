from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class ChatRequest:
    model: str
    base_url: str
    api_key: str
    temperature: float = 0.6
    timeout_sec: int = 60


class OpenAICompatibleClient:
    def __init__(self, request: ChatRequest) -> None:
        self.request = request
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.request.api_key}",
            }
        )

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        if not self.request.api_key.strip():
            raise RuntimeError("模型 API Key 未配置")
        endpoint = f"{self.request.base_url.rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.request.model,
            "temperature": self.request.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        resp = self.session.post(endpoint, json=payload, timeout=self.request.timeout_sec)
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("模型返回为空")
        content = ((choices[0] or {}).get("message") or {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("模型未返回有效文本")
        return content.strip()

