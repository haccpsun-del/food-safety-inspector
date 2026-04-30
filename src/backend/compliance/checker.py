"""Compliance checker — owned by Beta agent.

Orchestrates all rule engines for 식품제조업 (food manufacturing).
Runs Korean law checks first, then FDA Food Code cross-reference.

S1: All results are DRAFT. S2: Warn when law API key is not set.
"""

from __future__ import annotations

import logging
from typing import Any

from compliance.fda_food_code import (
    check_haccp_principles,
    check_sanitation_frequency,
    get_fda_food_code_summary,
)
from compliance.rules import (
    CheckResult,
    RuleSet,
    Verdict,
    check_additive_compliance,
    check_allergen_labeling,
    check_business_license,
    check_display_fields,
    check_expiry_date,
    check_facility_management,
    check_haccp_required,
    check_hazard_management,
    check_health_exam,
    check_hygiene_manager,
    check_product_report,
    check_raw_material,
    check_self_quality_inspection,
    check_traceability,
    check_waste_management,
)

logger = logging.getLogger("food-safety-inspector")


# ---------------------------------------------------------------------------
# 식품제조업 점검 항목 정의 (법령별 그룹)
# ---------------------------------------------------------------------------

FOOD_MANUFACTURING_CHECKS: dict[str, str] = {
    "식품위생법_37조_영업허가": "영업허가증 보유·유효기간",
    "식품위생법_37조_품목보고": "품목제조보고",
    "식품위생법_40조_위생관리인": "식품위생관리인 선임",
    "식품위생법_41조_건강진단": "종업원 건강진단 (연 1회)",
    "식품위생법_48조_HACCP": "HACCP 인증 (의무 업종)",
    "식품위생법_31조_자가품질검사": "자가품질검사 (정기)",
    "식품위생법_49조_이력추적": "식품이력추적관리 등록",
    "식품위생법_44조_원료관리": "원료 입고검사·보관온도",
    "표시광고법_4조_표시기준": "필수 표시 항목 9가지",
    "표시광고법_4조_유통기한": "유통기한·소비기한",
    "표시광고법_4조_알레르기": "알레르기 유발물질 표시",
    "첨가물공전_사용기준": "첨가물 허용 여부·사용 기준",
    "폐기물관리법_처리기준": "폐기물 처리계획·위탁계약",
    "건축물관리법_시설점검": "건축물 유지관리 점검",
    "식품안전기본법_위해관리": "위해평가·회수이력",
    "FDA_HACCP_7원칙": "HACCP 7원칙 서류 구비 (FDA 교차)",
    "FDA_온도기준": "온도 관리 기준 (FDA 교차)",
    "FDA_세척주기": "식품접촉면 세척주기 (FDA 교차)",
}


class ComplianceChecker:
    """
    식품제조업 엑셀 데이터 → 전체 법령 점검 → RuleSet 반환.

    row 구조 (엑셀 열 이름 기준):
      영업허가번호, 허가유효기간, 품목제조보고번호,
      식품위생관리인, 위생관리인자격, 위생관리인선임일,
      성명(or 종업원명), 건강진단일, 취업제한질병,
      HACCP인증, HACCP인증번호, HACCP인증일,
      자가품질검사일, 검사성적서번호, 식품유형,
      이력추적등록번호, 이력추적의무여부,
      원료입고검사, 원료유통기한, 원료보관온도, 원료보관기준온도,
      제품명, 내용량, 원재료명, 영양성분, 유통기한, 소비기한,
      제조년월일, 제조사, 원산지, 알레르기 유발물질,
      사용첨가물(or 첨가물),
      폐기물처리계획, 폐기물위탁계약(or 폐기물처리업체), 폐기물인계서,
      건축물점검일, 건축물점검결과,
      위해평가, 회수이력,
      세척주기
    """

    def __init__(
        self,
        business_type: str = "식품제조업",
        law_api_available: bool = False,
        include_fda_cross_check: bool = True,
    ) -> None:
        self.business_type = business_type
        self.law_api_available = law_api_available
        self.include_fda_cross_check = include_fda_cross_check

    def check(self, data: dict[str, list[dict[str, str]]]) -> dict[str, Any]:
        """Run all checks and return structured results."""
        ruleset = RuleSet()

        for sheet_name, rows in data.items():
            logger.info("Checking sheet: %s (%d rows)", sheet_name, len(rows))
            for i, row in enumerate(rows):
                logger.debug("Row %d: %s", i + 1, list(row.keys())[:5])
                self._check_row(ruleset, row)

        if not self.law_api_available:
            ruleset.add(CheckResult(
                rule_id="S2_WARNING",
                law_name="System",
                article="S2 Invariant",
                verdict=Verdict.WARNING,
                reason=(
                    "[원문 미검증] LAW_OC 미설정 — 법령 원문 대조 불가. "
                    "https://open.law.go.kr 에서 무료 발급 후 .env에 설정하세요."
                ),
            ))

        result: dict[str, Any] = {
            "business_type": self.business_type,
            "check_items": FOOD_MANUFACTURING_CHECKS,
            "summary": ruleset.summary(),
            "results": [r.as_dict() for r in ruleset.results],
            "by_law": self._group_by_law(ruleset),
            "draft_notice": "[초안 — 이 결과는 법적 효력이 없습니다. 전문가 최종 검토 필요]",
        }

        if self.include_fda_cross_check:
            result["fda_food_code_reference"] = get_fda_food_code_summary()

        return result

    def _check_row(self, ruleset: RuleSet, row: dict[str, str]) -> None:
        # ── 식품위생법 ─────────────────────────────────────────────────────
        ruleset.add(check_business_license(row))
        ruleset.add(check_product_report(row))
        ruleset.add(check_hygiene_manager(row))
        ruleset.add_many(check_health_exam(row))
        ruleset.add(check_haccp_required(row, self.business_type))
        ruleset.add(check_self_quality_inspection(row))
        ruleset.add(check_traceability(row))
        ruleset.add_many(check_raw_material(row))

        # ── 표시·광고법 ───────────────────────────────────────────────────
        ruleset.add(check_display_fields(row))
        ruleset.add(check_expiry_date(row))
        ruleset.add(check_allergen_labeling(row))

        # ── 첨가물공전 ────────────────────────────────────────────────────
        ruleset.add_many(check_additive_compliance(row))

        # ── 폐기물관리법 ──────────────────────────────────────────────────
        ruleset.add(check_waste_management(row))

        # ── 건축물관리법 ──────────────────────────────────────────────────
        ruleset.add(check_facility_management(row))

        # ── 식품안전기본법 ────────────────────────────────────────────────
        ruleset.add(check_hazard_management(row))

        # ── FDA Food Code 2022 교차 점검 (참고용) ─────────────────────────
        if self.include_fda_cross_check:
            ruleset.add_many(check_haccp_principles(row))
            ruleset.add(check_sanitation_frequency(row))

    @staticmethod
    def _group_by_law(ruleset: RuleSet) -> dict[str, dict[str, Any]]:
        """Group results by law name for report formatting."""
        groups: dict[str, list[dict[str, Any]]] = {}
        for r in ruleset.results:
            key = r.law_name.split("(")[0].strip()
            groups.setdefault(key, []).append(r.as_dict())

        return {
            law: {
                "items": items,
                "pass": sum(1 for i in items if i["verdict"] == "PASS"),
                "fail": sum(1 for i in items if i["verdict"] == "FAIL"),
                "warning": sum(1 for i in items if i["verdict"] == "WARNING"),
            }
            for law, items in groups.items()
        }
