"""Korean National Law Information API wrapper — owned by Gamma agent.

S2 invariant: Show warning when API key is not set (cannot verify law text).
Cache: 1-hour TTL for identical article queries.

API key: https://open.law.go.kr (free)
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.parse
import urllib.request
from typing import Any

logger = logging.getLogger("food-safety-inspector")

_CACHE: dict[str, tuple[float, Any]] = {}
_CACHE_TTL = 3600  # 1 hour
_PLACEHOLDER_KEY = "여기에_API키_입력"


def _get_api_key() -> str | None:
    key = os.environ.get("LAW_OC", "")
    return key if key and key != _PLACEHOLDER_KEY else None


def get_law_article(law_name: str, article: str) -> dict[str, Any]:
    """Fetch a specific law article text from the Korean National Law API.

    Returns:
        {
            "found": bool,
            "content": str,
            "verified": bool,
            "warning": str,
        }
    """
    api_key = _get_api_key()
    if not api_key:
        return {
            "found": False,
            "content": "",
            "verified": False,
            "warning": (
                "[원문 미검증 — LAW_OC 환경변수 미설정. "
                "https://open.law.go.kr 에서 무료 발급]"
            ),
        }

    cache_key = f"{law_name}_{article}"
    now = time.time()
    if cache_key in _CACHE:
        ts, cached = _CACHE[cache_key]
        if now - ts < _CACHE_TTL:
            return cached

    try:
        params = urllib.parse.urlencode({
            "OC": api_key,
            "target": "law",
            "type": "JSON",
            "query": f"{law_name} {article}",
        })
        url = f"https://www.law.go.kr/DRF/lawSearch.do?{params}"
        with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310
            body = json.loads(resp.read().decode("utf-8"))

        result: dict[str, Any] = {
            "found": True,
            "content": str(body),
            "verified": True,
            "warning": "",
        }
        _CACHE[cache_key] = (now, result)
        return result

    except Exception as exc:
        logger.warning("Law API request failed: %s", exc)
        return {
            "found": False,
            "content": "",
            "verified": False,
            "warning": f"[Article lookup failed: {exc}]",
        }
