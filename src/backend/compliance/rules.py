"""Korean food safety law compliance rules — owned by Beta agent.

Each Rule function evaluates a specific legal clause for compliance.
Rule ID format: {law_abbreviation}_{article_number} (e.g., 식위법_36조_1항)

S1 invariant: All verdicts are DRAFT — require expert final approval.
S2 invariant: Law citations must be cross-verified against official source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"
    NOT_APPLICABLE = "N/A"


@dataclass
class CheckResult:
    rule_id: str
    law_name: str
    article: str
    verdict: Verdict
    reason: str
    draft: bool = True  # S1: always Draft

    def as_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "law_name": self.law_name,
            "article": self.article,
            "verdict": self.verdict.value,
            "reason": self.reason,
            "draft": self.draft,
            "warning": "[초안 — 전문가 검토 필요]" if self.draft else "",
        }


@dataclass
class RuleSet:
    """Container for compliance check results."""
    results: list[CheckResult] = field(default_factory=list)

    def add(self, result: CheckResult) -> None:
        self.results.append(result)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if r.verdict == Verdict.FAIL)

    @property
    def warning_count(self) -> int:
        return sum(1 for r in self.results if r.verdict == Verdict.WARNING)

    def summary(self) -> dict[str, Any]:
        return {
            "total": len(self.results),
            "pass": sum(1 for r in self.results if r.verdict == Verdict.PASS),
            "fail": self.fail_count,
            "warning": self.warning_count,
            "na": sum(1 for r in self.results if r.verdict == Verdict.NOT_APPLICABLE),
            "draft_notice": "[초안 — 전문가 검토 필요]",  # S1
        }


# ---------------------------------------------------------------------------
# Korean food law reference data
# ---------------------------------------------------------------------------

LAWS: dict[str, str] = {
    "식품위생법": "식위법",
    "축산물 위생관리법": "축위법",
    "건축물관리법": "건축법",
    "식품등의 표시·광고에 관한 법률": "표시광고법",
    "폐기물관리법": "폐기물법",
    "식품의 기준 및 규격": "식품공전",
    "식품첨가물의 기준 및 규격": "첨가물공전",
    "식품안전기본법": "식품안전법",
}

REQUIRED_DISPLAY_FIELDS: list[str] = [
    "제품명", "내용량", "원재료명", "영양성분",
    "유통기한", "제조년월일", "제조사", "원산지", "알레르기 유발물질",
]

HACCP_MANDATORY_BUSINESS_TYPES: set[str] = {
    "집단급식소", "식품제조가공업", "즉석판매제조가공업",
}


# ---------------------------------------------------------------------------
# Rule implementations
# ---------------------------------------------------------------------------

def check_display_fields(record: dict[str, str]) -> CheckResult:
    """Check mandatory labeling fields under 식품등의 표시·광고법 §4."""
    missing = [f for f in REQUIRED_DISPLAY_FIELDS if not record.get(f)]
    if not missing:
        return CheckResult(
            rule_id="표시광고법_4조",
            law_name="식품등의 표시·광고에 관한 법률",
            article="제4조",
            verdict=Verdict.PASS,
            reason="All mandatory display fields present",
        )
    return CheckResult(
        rule_id="표시광고법_4조",
        law_name="식품등의 표시·광고에 관한 법률",
        article="제4조",
        verdict=Verdict.FAIL,
        reason=f"Missing mandatory display fields: {', '.join(missing)}",
    )


def check_haccp_required(record: dict[str, str], business_type: str) -> CheckResult:
    """Check HACCP certification requirement under 식품위생법 §48."""
    if business_type not in HACCP_MANDATORY_BUSINESS_TYPES:
        return CheckResult(
            rule_id="식위법_48조",
            law_name="식품위생법",
            article="제48조",
            verdict=Verdict.NOT_APPLICABLE,
            reason=f"'{business_type}' is not a HACCP-mandatory business type",
        )
    has_haccp = record.get("HACCP인증", "").strip() not in ("", "없음", "미적용")
    return CheckResult(
        rule_id="식위법_48조",
        law_name="식품위생법",
        article="제48조",
        verdict=Verdict.PASS if has_haccp else Verdict.FAIL,
        reason=(
            "HACCP certification confirmed"
            if has_haccp
            else "HACCP mandatory business type but certification record missing"
        ),
    )
