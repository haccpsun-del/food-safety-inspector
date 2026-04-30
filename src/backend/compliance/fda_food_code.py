"""FDA Food Code 2022 rules — cross-mapped to Korean food safety laws.

FDA Food Code is a US federal advisory standard.
It is used as a secondary reference alongside Korean law (식품위생법 etc.).

Source: FDA Food Code 2022 (https://www.fda.gov/food/fda-food-code/food-code-2022)
Priority: Korean law > FDA Food Code (reference only)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from compliance.rules import CheckResult, Verdict


# ---------------------------------------------------------------------------
# Temperature standards — FDA Food Code §3-501 series
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TemperatureStandard:
    category: str
    min_temp_c: float | None  # minimum temperature (hot holding)
    max_temp_c: float | None  # maximum temperature (cold storage)
    fda_section: str
    korean_equivalent: str


TEMPERATURE_STANDARDS: list[TemperatureStandard] = [
    TemperatureStandard(
        category="cold_storage_tcs",
        min_temp_c=None,
        max_temp_c=5.0,
        fda_section="§3-501.16(B)",
        korean_equivalent="식품위생법 시행규칙 별표 (냉장 10°C 이하, 어류 5°C 이하)",
    ),
    TemperatureStandard(
        category="hot_holding",
        min_temp_c=57.0,
        max_temp_c=None,
        fda_section="§3-501.16(A)",
        korean_equivalent="식품위생법 시행규칙 별표 (가열판매 60°C 이상)",
    ),
    TemperatureStandard(
        category="cooking_poultry",
        min_temp_c=74.0,
        max_temp_c=None,
        fda_section="§3-401.11(A)(1)",
        korean_equivalent="식품공전 축산물 가공기준",
    ),
    TemperatureStandard(
        category="cooking_pork_beef",
        min_temp_c=68.0,
        max_temp_c=None,
        fda_section="§3-401.11(A)(2)",
        korean_equivalent="식품공전 축산물 가공기준",
    ),
    TemperatureStandard(
        category="cooling_phase1",
        min_temp_c=None,
        max_temp_c=21.0,
        fda_section="§3-501.14(A)(1)",
        korean_equivalent="식품위생법 시행규칙 제57조 (조리식품 냉각 기준)",
    ),
    TemperatureStandard(
        category="cooling_phase2",
        min_temp_c=None,
        max_temp_c=5.0,
        fda_section="§3-501.14(A)(2)",
        korean_equivalent="식품위생법 시행규칙 제57조",
    ),
]

_TEMP_MAP: dict[str, TemperatureStandard] = {s.category: s for s in TEMPERATURE_STANDARDS}


def _section_to_rule_id(section: str) -> str:
    return "FDA_" + section.replace("§", "").replace(".", "_").replace("(", "").replace(")", "")


def check_temperature(category: str, actual_temp_c: float) -> CheckResult:
    """Evaluate whether a measured temperature meets FDA Food Code standards."""
    std = _TEMP_MAP.get(category)
    if std is None:
        return CheckResult(
            rule_id="FDA_TEMP_UNKNOWN",
            law_name="FDA Food Code 2022 (reference)",
            article="§3-501",
            verdict=Verdict.NOT_APPLICABLE,
            reason=f"No temperature standard defined for category '{category}'",
        )

    rule_id = _section_to_rule_id(std.fda_section)
    law_name = f"FDA Food Code 2022 (reference) / {std.korean_equivalent}"

    if std.max_temp_c is not None and actual_temp_c > std.max_temp_c:
        return CheckResult(
            rule_id=rule_id,
            law_name=law_name,
            article=std.fda_section,
            verdict=Verdict.FAIL,
            reason=(
                f"{category}: measured {actual_temp_c}°C — "
                f"FDA requires ≤{std.max_temp_c}°C. Korean ref: {std.korean_equivalent}"
            ),
        )
    if std.min_temp_c is not None and actual_temp_c < std.min_temp_c:
        return CheckResult(
            rule_id=rule_id,
            law_name=law_name,
            article=std.fda_section,
            verdict=Verdict.FAIL,
            reason=(
                f"{category}: measured {actual_temp_c}°C — "
                f"FDA requires ≥{std.min_temp_c}°C. Korean ref: {std.korean_equivalent}"
            ),
        )
    return CheckResult(
        rule_id=rule_id,
        law_name=law_name,
        article=std.fda_section,
        verdict=Verdict.PASS,
        reason=f"{category}: {actual_temp_c}°C meets standard",
    )


# ---------------------------------------------------------------------------
# HACCP 7 principles checklist (FDA Food Code §8-201 + 식품위생법 §48)
# ---------------------------------------------------------------------------

HACCP_PRINCIPLES: list[dict[str, str]] = [
    {
        "no": "1",
        "principle": "Hazard Analysis (위해요소 분석)",
        "fda_ref": "HACCP Principle 1",
        "korean_ref": "식품위생법 제48조 / HACCP 기준 제3조",
        "check_field": "위해요소분석",
    },
    {
        "no": "2",
        "principle": "CCP Identification (중요관리점 결정)",
        "fda_ref": "HACCP Principle 2",
        "korean_ref": "식품위생법 제48조 / HACCP 기준 제4조",
        "check_field": "CCP",
    },
    {
        "no": "3",
        "principle": "Critical Limits (한계기준 설정)",
        "fda_ref": "HACCP Principle 3",
        "korean_ref": "HACCP 기준 제5조",
        "check_field": "한계기준",
    },
    {
        "no": "4",
        "principle": "Monitoring (모니터링 방법 수립)",
        "fda_ref": "HACCP Principle 4",
        "korean_ref": "HACCP 기준 제6조",
        "check_field": "모니터링",
    },
    {
        "no": "5",
        "principle": "Corrective Actions (시정조치 방법 수립)",
        "fda_ref": "HACCP Principle 5",
        "korean_ref": "HACCP 기준 제7조",
        "check_field": "시정조치",
    },
    {
        "no": "6",
        "principle": "Verification (검증 방법 수립)",
        "fda_ref": "HACCP Principle 6",
        "korean_ref": "HACCP 기준 제8조",
        "check_field": "검증",
    },
    {
        "no": "7",
        "principle": "Record-Keeping (기록·문서화)",
        "fda_ref": "HACCP Principle 7",
        "korean_ref": "HACCP 기준 제9조 / 식품위생법 제48조제5항",
        "check_field": "기록",
    },
]


def check_haccp_principles(record: dict[str, str]) -> list[CheckResult]:
    """Check HACCP 7 principles documentation in an Excel record."""
    results: list[CheckResult] = []
    empty_values = {"", "없음", "미작성", "N/A", "-"}
    for p in HACCP_PRINCIPLES:
        value = record.get(p["check_field"], "").strip()
        has_value = bool(value) and value not in empty_values
        results.append(
            CheckResult(
                rule_id=f"HACCP_P{p['no']}",
                law_name=f"FDA Food Code 2022 ({p['fda_ref']}) / {p['korean_ref']}",
                article=p["fda_ref"],
                verdict=Verdict.PASS if has_value else Verdict.FAIL,
                reason=(
                    f"HACCP {p['principle']}: recorded ('{value[:30]}')"
                    if has_value
                    else f"HACCP {p['principle']}: missing — possible 식품위생법 §48 violation"
                ),
            )
        )
    return results


# ---------------------------------------------------------------------------
# Sanitation standard — FDA §4-602.11 / 식품위생법 §3
# ---------------------------------------------------------------------------

def check_sanitation_frequency(record: dict[str, str]) -> CheckResult:
    """Check food-contact surface cleaning frequency (FDA: every 4h / KR: ≥1x/day)."""
    cleaning_interval = record.get("세척주기", "").strip()
    if not cleaning_interval:
        return CheckResult(
            rule_id="FDA_4_602_11",
            law_name="FDA Food Code 2022 §4-602.11 (reference) / 식품위생법 제3조",
            article="§4-602.11",
            verdict=Verdict.WARNING,
            reason=(
                "Cleaning interval not recorded — "
                "FDA requires every 4h; Korean law requires ≥1x/day"
            ),
        )
    return CheckResult(
        rule_id="FDA_4_602_11",
        law_name="FDA Food Code 2022 §4-602.11 (reference) / 식품위생법 제3조",
        article="§4-602.11",
        verdict=Verdict.PASS,
        reason=f"Cleaning interval recorded: '{cleaning_interval}'",
    )


def get_fda_food_code_summary() -> dict[str, Any]:
    """Return FDA Food Code 2022 coverage summary for report inclusion."""
    return {
        "source": "FDA Food Code 2022",
        "url": "https://www.fda.gov/food/fda-food-code/food-code-2022",
        "note": "US federal advisory standard — for cross-reference only. Korean law takes precedence.",
        "covered_areas": [
            "Temperature management (cold storage, hot holding, cooking, cooling)",
            "HACCP 7 principles checklist",
            "Food-contact surface cleaning frequency",
        ],
        "temperature_standards_count": len(TEMPERATURE_STANDARDS),
        "haccp_principles_count": len(HACCP_PRINCIPLES),
    }
