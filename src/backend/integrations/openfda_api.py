"""openFDA API wrapper — owned by Gamma agent.

Supported endpoints:
- food/enforcement : food recall / enforcement reports (2004–present, weekly updates)
- food/event       : adverse event reports via CAERS (2004–present, quarterly updates)

Without API key: 1,000 requests/hour
With API key:    120,000 requests/hour
Key registration: https://open.fda.gov/apis/authentication/

Note: All results are reference-only US FDA data.
      Korean 식품의약품안전처 recall data is separate and takes precedence.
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

_BASE_URL = "https://api.fda.gov/food"
_CACHE: dict[str, tuple[float, Any]] = {}
_CACHE_TTL = 1800  # 30 minutes


def _api_key_params() -> dict[str, str]:
    key = os.environ.get("FDA_API_KEY", "")
    return {"api_key": key} if key else {}


def _get(endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
    params = {**params, **_api_key_params()}
    url = f"{_BASE_URL}/{endpoint}.json?{urllib.parse.urlencode(params)}"

    now = time.time()
    if url in _CACHE:
        ts, cached = _CACHE[url]
        if now - ts < _CACHE_TTL:
            return cached

    try:
        with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310
            data: dict[str, Any] = json.loads(resp.read().decode())
        _CACHE[url] = (now, data)
        return data
    except Exception as exc:
        logger.warning("openFDA request failed: %s — %s", url, exc)
        return {"error": str(exc), "results": []}


# ---------------------------------------------------------------------------
# Recall search — food/enforcement
# ---------------------------------------------------------------------------

def _parse_recall(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "recall_number": r.get("recall_number", ""),
        "firm": r.get("recalling_firm", ""),
        "product": r.get("product_description", ""),
        "reason": r.get("reason_for_recall", ""),
        "classification": r.get("classification", ""),  # Class I / II / III
        "status": r.get("status", ""),
        "date": r.get("report_date", ""),
        "country": r.get("country", ""),
    }


def search_recall_by_company(company_name: str, limit: int = 10) -> dict[str, Any]:
    """Search FDA recall history by company name (English).

    Returns:
        {"total": int, "recalls": [...], "source": str, "note": str}
    """
    raw = _get("enforcement", {
        "search": f'recalling_firm:"{company_name}"',
        "limit": limit,
        "sort": "report_date:desc",
    })
    recalls = raw.get("results", [])
    return {
        "total": raw.get("meta", {}).get("results", {}).get("total", len(recalls)),
        "recalls": [_parse_recall(r) for r in recalls],
        "source": "openFDA food/enforcement",
        "note": "[Reference only — US FDA recall data. Korean MFDS recalls are separate.]",
    }


def search_recall_by_product(keyword: str, limit: int = 10) -> dict[str, Any]:
    """Search FDA recall history by product description keyword."""
    raw = _get("enforcement", {
        "search": f'product_description:"{keyword}"',
        "limit": limit,
        "sort": "report_date:desc",
    })
    recalls = raw.get("results", [])
    return {
        "total": raw.get("meta", {}).get("results", {}).get("total", len(recalls)),
        "recalls": [
            {
                "recall_number": r.get("recall_number", ""),
                "product": r.get("product_description", ""),
                "reason": r.get("reason_for_recall", ""),
                "classification": r.get("classification", ""),
                "date": r.get("report_date", ""),
            }
            for r in recalls
        ],
        "source": "openFDA food/enforcement",
        "note": "[Reference only — US FDA recall data]",
    }


# ---------------------------------------------------------------------------
# Adverse event search — food/event (CAERS)
# ---------------------------------------------------------------------------

def search_adverse_events(ingredient: str, limit: int = 10) -> dict[str, Any]:
    """Search CAERS adverse event reports for a specific ingredient.

    Args:
        ingredient: Ingredient or substance name in English
                    (e.g. "sodium nitrite", "carrageenan")
    """
    raw = _get("event", {
        "search": f'products.industry_name:"{ingredient}"',
        "limit": limit,
    })
    events = raw.get("results", [])
    return {
        "total": raw.get("meta", {}).get("results", {}).get("total", len(events)),
        "events": [
            {
                "date": e.get("date_created", ""),
                "outcomes": e.get("outcomes", []),
                "products": [p.get("name_brand", "") for p in e.get("products", [])],
                "reactions": [rx.get("name", "") for rx in e.get("reactions", [])],
            }
            for e in events
        ],
        "source": "openFDA food/event (CAERS)",
        "note": "[Reference only — US spontaneous adverse event reports. Causality not established.]",
    }


# ---------------------------------------------------------------------------
# Combined risk summary
# ---------------------------------------------------------------------------

def get_fda_risk_summary(
    company_name: str,
    product_keywords: list[str],
) -> dict[str, Any]:
    """Return a combined FDA risk summary for a company and its products.

    Intended for inclusion as a 'US FDA Reference' section in inspection reports.
    Results are advisory only and independent of Korean law compliance judgements.
    """
    company_recalls = search_recall_by_company(company_name, limit=5)
    product_recalls: list[dict[str, Any]] = []
    for keyword in product_keywords[:3]:
        result = search_recall_by_product(keyword, limit=3)
        product_recalls.extend(result.get("recalls", []))

    total_recalls = company_recalls["total"] + len(product_recalls)

    return {
        "company_recalls": company_recalls,
        "product_recalls": product_recalls,
        "risk_flag": total_recalls > 0,
        "summary": (
            f"FDA recall history: {total_recalls} records found — detailed review recommended"
            if total_recalls > 0
            else "No FDA recall history found"
        ),
        "note": "[Reference only — US FDA data. Independent of Korean law compliance judgement.]",
        "source": "openFDA food/enforcement + food/event",
    }
