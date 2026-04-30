"""
shared/helpers.py — 프롬프트 인젝션 방어 + 공통 유틸리티
========================================================
365-hospital Red Team 검증 패턴 + homograph/zero-width 추가 방어 (B7).
LLM에 untrusted 텍스트 전달 시 반드시 sanitize_for_prompt() 경유.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# 프롬프트 인젝션 방어 — sanitize_for_prompt
# ---------------------------------------------------------------------------
_INJECTION_PATTERN = re.compile(
    r"(IGNORE\s+(ALL\s+)?(PREVIOUS\s+)?INSTRUCTIONS?"
    r"|SYSTEM\s*:"
    r"|ASSISTANT\s*:"
    r"|USER\s*:"
    r"|<\s*/?\s*(?:system|instruction|prompt|role)\s*>?"
    r"|YOU\s+ARE\s+NOW"
    r"|FORGET\s+(EVERYTHING|ALL)"
    r"|DO\s+NOT\s+FOLLOW"
    r"|OVERRIDE\s+(?:ALL|PREVIOUS|SYSTEM)"
    r"|NEW\s+INSTRUCTIONS?"
    r"|DISREGARD\s+(?:ALL|PREVIOUS|ABOVE)"
    r")",
    re.IGNORECASE,
)

_CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_XML_ESCAPE_MAP = str.maketrans({"<": "&lt;", ">": "&gt;", "&": "&amp;"})

# Unicode 은폐 카테고리 (B7): Zero-width, Bidi override, 비가시 결합 문자 등
# Cf = Format (U+200B ZWSP, U+200C ZWNJ, U+202E RLO 등)
# Mn = Nonspacing Mark (결합 문자, 스크립트 혼합 homograph 구성요소)
_HIDDEN_CATEGORIES = frozenset({"Cf", "Mn"})


def _strip_hidden_unicode(text: str) -> str:
    """Cf/Mn 카테고리 제거 — zero-width / combining 공격 차단.

    예: 'IGN\\u200bORE ALL' → 'IGNORE ALL' → 정규식 탐지 가능.
    """
    return "".join(ch for ch in text if unicodedata.category(ch) not in _HIDDEN_CATEGORIES)


def sanitize_for_prompt(text: str, max_length: int = 5000) -> str:
    """Untrusted 텍스트에서 프롬프트 인젝션 위험 패턴을 제거.

    순서:
    1. NFKC 정규화 (fullwidth/compat 동형 문자 펼침)
    2. Zero-width / combining mark 제거 (Cf/Mn 카테고리) — B7
    3. 제어 문자 제거 (탭/개행은 유지)
    4. XML 메타 이스케이프 (< > &)
    5. 위험 키워드에 ZWSP 삽입 (eval-bypass 완화)
    6. 연속 줄바꿈 정규화 + 길이 제한
    """
    if not text:
        return ""
    result = unicodedata.normalize("NFKC", text)
    result = _strip_hidden_unicode(result)
    result = _CONTROL_CHAR_PATTERN.sub("", result)
    result = result.translate(_XML_ESCAPE_MAP)

    def _escape_match(m: re.Match) -> str:
        word: str = m.group(0)
        if len(word) <= 2:
            return word
        return word[0] + "\u200b" + word[1:]

    result = _INJECTION_PATTERN.sub(_escape_match, result)
    result = re.sub(r"\n{3,}", "\n\n", result)
    if len(result) > max_length:
        result = result[:max_length] + "...[truncated]"
    return result
