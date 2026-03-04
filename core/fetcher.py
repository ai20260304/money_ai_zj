from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class Hotspot:
    title: str
    summary: str
    source: str
    symbol: str = ""
    url: str = ""


class EastmoneyHotspotFetcher:
    """Fetches stock hotspots from public Eastmoney quote APIs."""

    API_URL = "https://push2.eastmoney.com/api/qt/clist/get"
    COMMON_PARAMS = {
        "pn": 1,
        "po": 1,
        "np": 1,
        "ut": "bd1d9ddb04089700cf9c27f6f7426281",
        "fltt": 2,
        "invt": 2,
    }

    def __init__(self, timeout_sec: int = 12) -> None:
        self.timeout_sec = timeout_sec
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                )
            }
        )

    def fetch(self, limit: int = 12) -> list[Hotspot]:
        hotspots = self._fetch_top_movers(limit=limit)
        if hotspots:
            return hotspots
        raise RuntimeError("未获取到有效热点数据")

    def _fetch_top_movers(self, limit: int) -> list[Hotspot]:
        params = dict(self.COMMON_PARAMS)
        params.update(
            {
                "fid": "f3",
                "pz": max(10, limit),
                "fs": "m:0+t:6,m:0+t:13,m:1+t:2,m:1+t:23",
                "fields": "f12,f14,f2,f3,f4,f5,f6,f15,f16",
            }
        )
        data = self._request_json(params)
        diff = ((data or {}).get("data") or {}).get("diff") or []
        result: list[Hotspot] = []
        for item in diff:
            name = str(item.get("f14") or "").strip()
            code = str(item.get("f12") or "").strip()
            if not name or not code:
                continue
            latest = self._to_float(item.get("f2"))
            pct = self._to_float(item.get("f3"))
            turn = self._to_float(item.get("f5"))
            change = self._to_float(item.get("f4"))
            title = f"{name} {pct:+.2f}%"
            summary = (
                f"{name}({code})最新价{latest:.2f}，涨跌额{change:+.2f}，"
                f"成交量约{turn:.0f}手，短线关注资金持续性。"
            )
            result.append(
                Hotspot(
                    title=title,
                    summary=summary,
                    symbol=code,
                    source="东方财富涨幅榜",
                    url=f"https://quote.eastmoney.com/{code}.html",
                )
            )
            if len(result) >= limit:
                break
        return result

    def _request_json(self, params: dict[str, Any]) -> dict[str, Any]:
        response = self.session.get(self.API_URL, params=params, timeout=self.timeout_sec)
        response.raise_for_status()
        return response.json()

    @staticmethod
    def _to_float(value: Any) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

