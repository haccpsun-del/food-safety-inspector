"""Korean food safety law compliance rules — owned by Beta agent.

Rule ID format: {law_abbreviation}_{article} (e.g., 식위법_36조)
S1: All verdicts are DRAFT — require expert final approval.
S2: Law citations must be cross-verified against official source.

Covered laws:
  - 식품위생법 (식위법)
  - 식품등의 표시·광고에 관한 법률 (표시광고법)
  - 첨가물공전
  - 폐기물관리법
  - 건축물관리법
  - 식품안전기본법
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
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

    def add_many(self, results: list[CheckResult]) -> None:
        self.results.extend(results)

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
            "draft_notice": "[초안 — 전문가 검토 필요]",
        }


# ---------------------------------------------------------------------------
# Reference data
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

# 식품위생법 제36조 업종 목록
FOOD_MANUFACTURING_TYPES: set[str] = {
    "식품제조업", "식품제조·가공업", "식품가공업",
    "즉석판매제조가공업", "식품소분업",
}

HACCP_MANDATORY_BUSINESS_TYPES: set[str] = {
    "집단급식소", "식품제조가공업", "식품제조·가공업",
    "식품제조업", "즉석판매제조가공업",
}

# 식품위생법 제41조 취업 제한 질병
RESTRICTED_DISEASES: list[str] = [
    "장티푸스", "파라티푸스", "세균성이질", "장출혈성대장균감염증",
    "A형간염", "결핵(비감염성 제외)",
]

# 첨가물공전 허용 첨가물 예시 (주요 항목 — 실제 공전 기준으로 확장 필요)
ALLOWED_ADDITIVES: set[str] = {
    "소르빈산", "소르빈산칼륨", "소르빈산칼슘",
    "안식향산", "안식향산나트륨", "안식향산칼륨",
    "아황산나트륨", "차아황산나트륨", "메타중아황산칼륨",
    "프로피온산", "프로피온산나트륨", "프로피온산칼슘",
    "구연산", "구연산나트륨", "구연산칼륨",
    "L-아스코르빈산", "토코페롤",
    "카라멜색소Ⅰ", "카라멜색소Ⅱ", "카라멜색소Ⅲ", "카라멜색소Ⅳ",
    "타르색소", "적색2호", "적색40호", "황색4호", "황색5호", "청색1호", "청색2호",
    "MSG", "L-글루탐산나트륨",
    "스테비올배당체", "수크랄로스", "아세설팜칼륨", "아스파탐",
    "카르복시메틸셀룰로오스나트륨", "잔탄검", "카라기난", "구아검",
    "레시틴", "글리세린지방산에스테르",
}

# 자가품질검사 주기 기준 (식품위생법 시행규칙 제31조)
# 식품유형별 검사주기 (일 단위)
SELF_INSPECTION_INTERVALS: dict[str, int] = {
    "과자류": 6 * 30,
    "빵류": 6 * 30,
    "면류": 6 * 30,
    "음료류": 6 * 30,
    "주류": 6 * 30,
    "유가공품": 3 * 30,
    "식육가공품": 3 * 30,
    "냉동식품": 6 * 30,
    "레토르트식품": 6 * 30,
    "어육가공품": 3 * 30,
    "기타": 6 * 30,  # default
}


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

_EMPTY = {"", "없음", "미작성", "N/A", "-", "해당없음", "미기재"}


def _present(value: str) -> bool:
    return bool(value.strip()) and value.strip() not in _EMPTY


def _parse_date(value: str) -> date | None:
    for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d", "%Y년%m월%d일", "%Y%m%d"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _days_until(d: date) -> int:
    return (d - date.today()).days


# ---------------------------------------------------------------------------
# 식품위생법 — 영업 허가·신고 (제37조)
# ---------------------------------------------------------------------------

def check_business_license(record: dict[str, str]) -> CheckResult:
    """식품위생법 제37조: 영업허가증 보유 및 유효기간 확인."""
    license_no = record.get("영업허가번호", "").strip()
    expiry_str = record.get("허가유효기간", "").strip()

    if not _present(license_no):
        return CheckResult(
            rule_id="식위법_37조_허가번호",
            law_name="식품위생법",
            article="제37조",
            verdict=Verdict.FAIL,
            reason="영업허가번호 미기재 — 식품위생법 제37조 허가 의무 위반 가능성",
        )

    if not _present(expiry_str):
        return CheckResult(
            rule_id="식위법_37조_유효기간",
            law_name="식품위생법",
            article="제37조",
            verdict=Verdict.WARNING,
            reason=f"허가번호({license_no}) 확인됨. 허가유효기간 미기재 — 갱신 필요 여부 확인 요망",
        )

    expiry = _parse_date(expiry_str)
    if expiry is None:
        return CheckResult(
            rule_id="식위법_37조_유효기간",
            law_name="식품위생법",
            article="제37조",
            verdict=Verdict.WARNING,
            reason=f"허가유효기간 날짜 형식 불명확: '{expiry_str}' — YYYY-MM-DD 형식 권장",
        )

    days_left = _days_until(expiry)
    if days_left < 0:
        return CheckResult(
            rule_id="식위법_37조_유효기간",
            law_name="식품위생법",
            article="제37조",
            verdict=Verdict.FAIL,
            reason=f"영업허가 만료 ({abs(days_left)}일 경과) — 즉시 갱신 필요",
        )
    if days_left < 90:
        return CheckResult(
            rule_id="식위법_37조_유효기간",
            law_name="식품위생법",
            article="제37조",
            verdict=Verdict.WARNING,
            reason=f"영업허가 만료 {days_left}일 전 — 갱신 준비 필요",
        )

    return CheckResult(
        rule_id="식위법_37조",
        law_name="식품위생법",
        article="제37조",
        verdict=Verdict.PASS,
        reason=f"영업허가 유효 (만료까지 {days_left}일, 허가번호: {license_no})",
    )


def check_product_report(record: dict[str, str]) -> CheckResult:
    """식품위생법 제37조: 품목제조보고 확인."""
    report_no = record.get("품목제조보고번호", "").strip()
    product_name = record.get("제품명", "").strip()

    if not _present(report_no):
        return CheckResult(
            rule_id="식위법_37조_품목보고",
            law_name="식품위생법",
            article="제37조제4항",
            verdict=Verdict.FAIL,
            reason=f"품목제조보고번호 미기재 — 제품 '{product_name}' 제조 전 품목제조보고 의무",
        )

    return CheckResult(
        rule_id="식위법_37조_품목보고",
        law_name="식품위생법",
        article="제37조제4항",
        verdict=Verdict.PASS,
        reason=f"품목제조보고 확인 (번호: {report_no}, 제품: {product_name})",
    )


# ---------------------------------------------------------------------------
# 식품위생법 — 식품위생관리인 (제40조)
# ---------------------------------------------------------------------------

def check_hygiene_manager(record: dict[str, str]) -> CheckResult:
    """식품위생법 제40조: 식품위생관리인 선임 확인."""
    manager_name = record.get("식품위생관리인", "").strip()
    manager_qual = record.get("위생관리인자격", "").strip()
    appoint_date_str = record.get("위생관리인선임일", "").strip()

    if not _present(manager_name):
        return CheckResult(
            rule_id="식위법_40조",
            law_name="식품위생법",
            article="제40조",
            verdict=Verdict.FAIL,
            reason="식품위생관리인 미선임 — 식품위생법 제40조 위반",
        )

    issues = []
    if not _present(manager_qual):
        issues.append("자격 미기재")
    if not _present(appoint_date_str):
        issues.append("선임일 미기재")

    if issues:
        return CheckResult(
            rule_id="식위법_40조",
            law_name="식품위생법",
            article="제40조",
            verdict=Verdict.WARNING,
            reason=f"식품위생관리인 '{manager_name}' 선임됨. 보완 필요: {', '.join(issues)}",
        )

    return CheckResult(
        rule_id="식위법_40조",
        law_name="식품위생법",
        article="제40조",
        verdict=Verdict.PASS,
        reason=f"식품위생관리인 선임 확인 (성명: {manager_name}, 자격: {manager_qual})",
    )


# ---------------------------------------------------------------------------
# 식품위생법 — 건강진단 (제41조)
# ---------------------------------------------------------------------------

def check_health_exam(record: dict[str, str]) -> list[CheckResult]:
    """식품위생법 제41조: 종업원 건강진단 연 1회 이상 실시 확인."""
    results: list[CheckResult] = []

    exam_date_str = record.get("건강진단일", "").strip()
    employee_name = record.get("성명", record.get("종업원명", "종업원")).strip()
    disease_check = record.get("취업제한질병", "").strip()

    # 건강진단일 확인
    if not _present(exam_date_str):
        results.append(CheckResult(
            rule_id="식위법_41조_미실시",
            law_name="식품위생법",
            article="제41조",
            verdict=Verdict.FAIL,
            reason=f"'{employee_name}' 건강진단일 미기재 — 연 1회 이상 실시 의무",
        ))
    else:
        exam_date = _parse_date(exam_date_str)
        if exam_date is None:
            results.append(CheckResult(
                rule_id="식위법_41조_날짜오류",
                law_name="식품위생법",
                article="제41조",
                verdict=Verdict.WARNING,
                reason=f"'{employee_name}' 건강진단일 형식 불명확: '{exam_date_str}'",
            ))
        else:
            days_since = (date.today() - exam_date).days
            if days_since > 365:
                results.append(CheckResult(
                    rule_id="식위법_41조_기간초과",
                    law_name="식품위생법",
                    article="제41조",
                    verdict=Verdict.FAIL,
                    reason=f"'{employee_name}' 건강진단 {days_since}일 경과 (마지막: {exam_date_str}) — 재검 필요",
                ))
            else:
                results.append(CheckResult(
                    rule_id="식위법_41조",
                    law_name="식품위생법",
                    article="제41조",
                    verdict=Verdict.PASS,
                    reason=f"'{employee_name}' 건강진단 유효 ({days_since}일 전 실시)",
                ))

    # 취업제한 질병 확인
    if _present(disease_check):
        matched = [d for d in RESTRICTED_DISEASES if d in disease_check]
        if matched:
            results.append(CheckResult(
                rule_id="식위법_41조_취업제한",
                law_name="식품위생법",
                article="제41조제2항",
                verdict=Verdict.FAIL,
                reason=f"'{employee_name}' 취업제한 질병 해당 가능성: {', '.join(matched)} — 즉시 업무 중단 필요",
            ))

    return results


# ---------------------------------------------------------------------------
# 식품위생법 — HACCP 적용 (제48조)
# ---------------------------------------------------------------------------

def check_haccp_required(record: dict[str, str], business_type: str) -> CheckResult:
    """식품위생법 제48조: HACCP 의무 적용 업종 확인."""
    if business_type not in HACCP_MANDATORY_BUSINESS_TYPES:
        return CheckResult(
            rule_id="식위법_48조",
            law_name="식품위생법",
            article="제48조",
            verdict=Verdict.NOT_APPLICABLE,
            reason=f"'{business_type}'은 HACCP 의무 적용 업종 아님",
        )

    cert_value = record.get("HACCP인증", "").strip()
    cert_no = record.get("HACCP인증번호", "").strip()
    cert_date_str = record.get("HACCP인증일", "").strip()

    if not _present(cert_value) and not _present(cert_no):
        return CheckResult(
            rule_id="식위법_48조",
            law_name="식품위생법",
            article="제48조",
            verdict=Verdict.FAIL,
            reason=f"HACCP 의무 적용 업종({business_type})이나 인증 미확인 — 식품위생법 제48조 위반",
        )

    # 인증 유효기간 확인 (3년 갱신)
    if _present(cert_date_str):
        cert_date = _parse_date(cert_date_str)
        if cert_date:
            days_since = (date.today() - cert_date).days
            if days_since > 3 * 365:
                return CheckResult(
                    rule_id="식위법_48조_갱신",
                    law_name="식품위생법",
                    article="제48조",
                    verdict=Verdict.WARNING,
                    reason=f"HACCP 인증 후 {days_since}일 경과 — 3년 주기 갱신 심사 확인 필요",
                )

    cert_info = cert_no if _present(cert_no) else cert_value
    return CheckResult(
        rule_id="식위법_48조",
        law_name="식품위생법",
        article="제48조",
        verdict=Verdict.PASS,
        reason=f"HACCP 인증 확인 ({cert_info})",
    )


# ---------------------------------------------------------------------------
# 식품위생법 — 자가품질검사 (제31조)
# ---------------------------------------------------------------------------

def check_self_quality_inspection(record: dict[str, str]) -> CheckResult:
    """식품위생법 제31조: 자가품질검사 주기 및 성적서 확인."""
    last_date_str = record.get("자가품질검사일", "").strip()
    result_no = record.get("검사성적서번호", "").strip()
    food_type = record.get("식품유형", "기타").strip()
    interval_days = SELF_INSPECTION_INTERVALS.get(food_type, SELF_INSPECTION_INTERVALS["기타"])

    if not _present(last_date_str):
        return CheckResult(
            rule_id="식위법_31조",
            law_name="식품위생법",
            article="제31조",
            verdict=Verdict.FAIL,
            reason=f"자가품질검사일 미기재 — '{food_type}' 기준 {interval_days // 30}개월마다 실시 의무",
        )

    last_date = _parse_date(last_date_str)
    if last_date is None:
        return CheckResult(
            rule_id="식위법_31조",
            law_name="식품위생법",
            article="제31조",
            verdict=Verdict.WARNING,
            reason=f"자가품질검사일 형식 불명확: '{last_date_str}'",
        )

    days_since = (date.today() - last_date).days
    if days_since > interval_days:
        return CheckResult(
            rule_id="식위법_31조_기간초과",
            law_name="식품위생법",
            article="제31조",
            verdict=Verdict.FAIL,
            reason=(
                f"자가품질검사 {days_since}일 경과 "
                f"(기준: {interval_days // 30}개월/{interval_days}일) — 재검 필요"
            ),
        )

    if not _present(result_no):
        return CheckResult(
            rule_id="식위법_31조_성적서",
            law_name="식품위생법",
            article="제31조",
            verdict=Verdict.WARNING,
            reason=f"자가품질검사 실시됨 ({last_date_str}). 검사성적서번호 미기재 — 성적서 보관 의무 확인",
        )

    return CheckResult(
        rule_id="식위법_31조",
        law_name="식품위생법",
        article="제31조",
        verdict=Verdict.PASS,
        reason=f"자가품질검사 유효 ({last_date_str}, 성적서: {result_no})",
    )


# ---------------------------------------------------------------------------
# 식품위생법 — 식품이력추적관리 (제49조)
# ---------------------------------------------------------------------------

def check_traceability(record: dict[str, str]) -> CheckResult:
    """식품위생법 제49조: 식품이력추적관리 등록 확인."""
    traceability_no = record.get("이력추적등록번호", "").strip()
    product_type = record.get("이력추적의무여부", "").strip()

    if _present(product_type) and product_type in ("해당없음", "미해당", "N"):
        return CheckResult(
            rule_id="식위법_49조",
            law_name="식품위생법",
            article="제49조",
            verdict=Verdict.NOT_APPLICABLE,
            reason="이력추적관리 의무 미해당 품목",
        )

    if not _present(traceability_no):
        return CheckResult(
            rule_id="식위법_49조",
            law_name="식품위생법",
            article="제49조",
            verdict=Verdict.WARNING,
            reason="이력추적등록번호 미기재 — 의무 대상 여부 및 등록 현황 확인 필요",
        )

    return CheckResult(
        rule_id="식위법_49조",
        law_name="식품위생법",
        article="제49조",
        verdict=Verdict.PASS,
        reason=f"식품이력추적 등록 확인 (번호: {traceability_no})",
    )


# ---------------------------------------------------------------------------
# 식품등의 표시·광고법 — 표시 기준 (제4조)
# ---------------------------------------------------------------------------

REQUIRED_DISPLAY_FIELDS: list[str] = [
    "제품명", "내용량", "원재료명", "영양성분",
    "유통기한", "제조년월일", "제조사", "원산지", "알레르기 유발물질",
]

ALLERGENS: list[str] = [
    "난류", "우유", "메밀", "땅콩", "대두", "밀", "고등어",
    "게", "새우", "돼지고기", "복숭아", "토마토", "아황산류",
    "호두", "닭고기", "쇠고기", "오징어", "조개류", "잣",
]


def check_display_fields(record: dict[str, str]) -> CheckResult:
    """표시광고법 제4조: 필수 표시 항목 9가지 확인."""
    missing = [f for f in REQUIRED_DISPLAY_FIELDS if not _present(record.get(f, ""))]
    if not missing:
        return CheckResult(
            rule_id="표시광고법_4조",
            law_name="식품등의 표시·광고에 관한 법률",
            article="제4조",
            verdict=Verdict.PASS,
            reason="필수 표시 항목 9가지 모두 확인됨",
        )
    return CheckResult(
        rule_id="표시광고법_4조",
        law_name="식품등의 표시·광고에 관한 법률",
        article="제4조",
        verdict=Verdict.FAIL,
        reason=f"필수 표시 항목 누락 ({len(missing)}건): {', '.join(missing)}",
    )


def check_expiry_date(record: dict[str, str]) -> CheckResult:
    """표시광고법 제4조 / 식품공전: 유통기한·소비기한 관리 확인."""
    expiry_str = record.get("유통기한", record.get("소비기한", "")).strip()
    mfg_str = record.get("제조년월일", "").strip()

    if not _present(expiry_str):
        return CheckResult(
            rule_id="표시광고법_4조_유통기한",
            law_name="식품등의 표시·광고에 관한 법률",
            article="제4조제1항제5호",
            verdict=Verdict.FAIL,
            reason="유통기한(소비기한) 미기재",
        )

    expiry = _parse_date(expiry_str)
    if expiry and _days_until(expiry) < 0:
        return CheckResult(
            rule_id="표시광고법_4조_유통기한만료",
            law_name="식품등의 표시·광고에 관한 법률",
            article="제4조제1항제5호",
            verdict=Verdict.FAIL,
            reason=f"유통기한 만료 ({expiry_str}) — 기한 경과 제품 판매·유통 금지",
        )

    # 제조일 대비 유통기한 설정 기간 확인 (30일 미만 이상 단기 주의)
    if expiry and _present(mfg_str):
        mfg = _parse_date(mfg_str)
        if mfg and expiry > mfg:
            shelf_days = (expiry - mfg).days
            if shelf_days < 7:
                return CheckResult(
                    rule_id="표시광고법_4조_유통기한단기",
                    law_name="식품등의 표시·광고에 관한 법률",
                    article="제4조",
                    verdict=Verdict.WARNING,
                    reason=f"유통기한이 제조일로부터 {shelf_days}일로 매우 짧음 — 설정 근거 확인 필요",
                )

    return CheckResult(
        rule_id="표시광고법_4조_유통기한",
        law_name="식품등의 표시·광고에 관한 법률",
        article="제4조제1항제5호",
        verdict=Verdict.PASS,
        reason=f"유통기한 기재 확인 ({expiry_str})",
    )


def check_allergen_labeling(record: dict[str, str]) -> CheckResult:
    """표시광고법 제4조: 알레르기 유발물질 표시 확인."""
    allergen_field = record.get("알레르기 유발물질", "").strip()
    raw_material = record.get("원재료명", "").strip()

    if not _present(allergen_field):
        return CheckResult(
            rule_id="표시광고법_4조_알레르기",
            law_name="식품등의 표시·광고에 관한 법률",
            article="제4조제1항제8호",
            verdict=Verdict.FAIL,
            reason="알레르기 유발물질 표시 미기재 — 해당 없음도 명시 필요",
        )

    # 원재료명에 알레르겐 포함되어 있는데 표시에 누락 여부 확인
    if _present(raw_material):
        found_in_raw = [a for a in ALLERGENS if a in raw_material]
        missing_in_label = [
            a for a in found_in_raw if a not in allergen_field
        ]
        if missing_in_label:
            return CheckResult(
                rule_id="표시광고법_4조_알레르기누락",
                law_name="식품등의 표시·광고에 관한 법률",
                article="제4조제1항제8호",
                verdict=Verdict.FAIL,
                reason=(
                    f"원재료에 알레르겐 포함되나 표시 누락 가능성: "
                    f"{', '.join(missing_in_label)} — 원문 확인 필요"
                ),
            )

    return CheckResult(
        rule_id="표시광고법_4조_알레르기",
        law_name="식품등의 표시·광고에 관한 법률",
        article="제4조제1항제8호",
        verdict=Verdict.PASS,
        reason=f"알레르기 유발물질 표시 확인: '{allergen_field[:50]}'",
    )


# ---------------------------------------------------------------------------
# 첨가물공전 — 사용 기준 확인
# ---------------------------------------------------------------------------

def check_additive_compliance(record: dict[str, str]) -> list[CheckResult]:
    """첨가물공전: 사용 첨가물 허용 여부 및 기준 확인."""
    results: list[CheckResult] = []
    additive_field = record.get("사용첨가물", record.get("첨가물", "")).strip()

    if not _present(additive_field):
        results.append(CheckResult(
            rule_id="첨가물공전_사용기준",
            law_name="식품첨가물의 기준 및 규격",
            article="사용기준",
            verdict=Verdict.NOT_APPLICABLE,
            reason="사용 첨가물 없음 또는 미기재",
        ))
        return results

    # 쉼표/슬래시로 분리
    additives = [a.strip() for a in re.split(r"[,/，]", additive_field) if a.strip()]

    for additive in additives:
        # 괄호 안 함량 제거 (예: "소르빈산칼륨(0.05%)" → "소르빈산칼륨")
        name = re.sub(r"\(.*?\)", "", additive).strip()
        if not name:
            continue

        matched = any(allowed in name or name in allowed for allowed in ALLOWED_ADDITIVES)
        if matched:
            results.append(CheckResult(
                rule_id=f"첨가물공전_{name}",
                law_name="식품첨가물의 기준 및 규격",
                article="사용기준",
                verdict=Verdict.PASS,
                reason=f"'{name}' — 첨가물공전 허용 첨가물 목록 확인됨 (사용량 기준은 별도 확인 필요)",
            ))
        else:
            results.append(CheckResult(
                rule_id=f"첨가물공전_{name}",
                law_name="식품첨가물의 기준 및 규격",
                article="사용기준",
                verdict=Verdict.WARNING,
                reason=f"'{name}' — 허용 목록 자동 확인 불가 (비정형 명칭 또는 목록 미포함). 첨가물공전 원문 대조 필요",
            ))

    return results


# ---------------------------------------------------------------------------
# 폐기물관리법 — 폐기물 처리 (제13조, 제18조)
# ---------------------------------------------------------------------------

def check_waste_management(record: dict[str, str]) -> CheckResult:
    """폐기물관리법 제13조·제18조: 식품 폐기물 처리 기준 확인."""
    waste_plan = record.get("폐기물처리계획", "").strip()
    waste_contract = record.get("폐기물위탁계약", record.get("폐기물처리업체", "")).strip()
    manifest = record.get("폐기물인계서", "").strip()

    if not _present(waste_plan) and not _present(waste_contract):
        return CheckResult(
            rule_id="폐기물법_13조",
            law_name="폐기물관리법",
            article="제13조·제18조",
            verdict=Verdict.FAIL,
            reason="폐기물처리계획 및 위탁처리계약 미기재 — 식품제조업 폐기물 적법 처리 의무 확인 필요",
        )

    if not _present(manifest):
        return CheckResult(
            rule_id="폐기물법_18조",
            law_name="폐기물관리법",
            article="제18조",
            verdict=Verdict.WARNING,
            reason=f"폐기물 처리 계획 확인됨. 폐기물인계서(인수·인계 확인서) 미기재 — 보관 의무 확인",
        )

    return CheckResult(
        rule_id="폐기물법_13조",
        law_name="폐기물관리법",
        article="제13조·제18조",
        verdict=Verdict.PASS,
        reason=f"폐기물 처리 관련 서류 확인됨 (업체: {waste_contract})",
    )


# ---------------------------------------------------------------------------
# 건축물관리법 — 시설 유지관리 (제12조)
# ---------------------------------------------------------------------------

def check_facility_management(record: dict[str, str]) -> CheckResult:
    """건축물관리법 제12조: 건축물 유지관리 점검 확인."""
    inspect_date_str = record.get("건축물점검일", "").strip()
    inspect_result = record.get("건축물점검결과", "").strip()

    if not _present(inspect_date_str):
        return CheckResult(
            rule_id="건축법_12조",
            law_name="건축물관리법",
            article="제12조",
            verdict=Verdict.WARNING,
            reason="건축물 유지관리 점검 기록 미기재 — 정기 점검(3년 주기) 이행 여부 확인 필요",
        )

    inspect_date = _parse_date(inspect_date_str)
    if inspect_date:
        days_since = (date.today() - inspect_date).days
        if days_since > 3 * 365:
            return CheckResult(
                rule_id="건축법_12조",
                law_name="건축물관리법",
                article="제12조",
                verdict=Verdict.FAIL,
                reason=f"건축물 유지관리 점검 {days_since}일 경과 — 3년 주기 점검 재실시 필요",
            )

    if _present(inspect_result) and inspect_result in ("불량", "불합격", "부적합"):
        return CheckResult(
            rule_id="건축법_12조_결과",
            law_name="건축물관리법",
            article="제12조",
            verdict=Verdict.FAIL,
            reason=f"건축물 유지관리 점검 결과 '{inspect_result}' — 시정 조치 필요",
        )

    return CheckResult(
        rule_id="건축법_12조",
        law_name="건축물관리법",
        article="제12조",
        verdict=Verdict.PASS,
        reason=f"건축물 유지관리 점검 확인 ({inspect_date_str})",
    )


# ---------------------------------------------------------------------------
# 식품안전기본법 — 위해식품 관리 (제7조)
# ---------------------------------------------------------------------------

def check_hazard_management(record: dict[str, str]) -> CheckResult:
    """식품안전기본법 제7조: 위해평가 및 위해식품 관리 확인."""
    hazard_eval = record.get("위해평가", "").strip()
    recall_history = record.get("회수이력", "").strip()

    if _present(recall_history) and recall_history not in ("없음", "해당없음", "N"):
        return CheckResult(
            rule_id="식품안전법_7조_회수",
            law_name="식품안전기본법",
            article="제7조",
            verdict=Verdict.FAIL,
            reason=f"회수 이력 기재됨: '{recall_history}' — 위해 원인 분석 및 재발방지 대책 확인 필요",
        )

    if not _present(hazard_eval):
        return CheckResult(
            rule_id="식품안전법_7조",
            law_name="식품안전기본법",
            article="제7조",
            verdict=Verdict.WARNING,
            reason="위해평가 기록 미기재 — 신규 원료·제조공정 변경 시 위해평가 실시 의무 확인",
        )

    return CheckResult(
        rule_id="식품안전법_7조",
        law_name="식품안전기본법",
        article="제7조",
        verdict=Verdict.PASS,
        reason=f"위해평가 기록 확인: '{hazard_eval[:40]}'",
    )


# ---------------------------------------------------------------------------
# 원료 관리 — 식품공전 / 식품위생법 제44조
# ---------------------------------------------------------------------------

def check_raw_material(record: dict[str, str]) -> list[CheckResult]:
    """식품공전 / 식품위생법 제44조: 원료 입고검사 및 보관 온도 확인."""
    results: list[CheckResult] = []

    # 원료 입고검사
    incoming_check = record.get("원료입고검사", "").strip()
    if not _present(incoming_check):
        results.append(CheckResult(
            rule_id="식위법_44조_원료검사",
            law_name="식품위생법",
            article="제44조",
            verdict=Verdict.FAIL,
            reason="원료 입고검사 기록 미기재 — 원료 규격 확인 의무",
        ))
    else:
        results.append(CheckResult(
            rule_id="식위법_44조_원료검사",
            law_name="식품위생법",
            article="제44조",
            verdict=Verdict.PASS,
            reason=f"원료 입고검사 확인: '{incoming_check[:40]}'",
        ))

    # 원료 유통기한
    raw_expiry_str = record.get("원료유통기한", "").strip()
    if _present(raw_expiry_str):
        raw_expiry = _parse_date(raw_expiry_str)
        if raw_expiry and _days_until(raw_expiry) < 0:
            results.append(CheckResult(
                rule_id="식품공전_원료유통기한",
                law_name="식품의 기준 및 규격",
                article="원료 보관기준",
                verdict=Verdict.FAIL,
                reason=f"원료 유통기한 만료 ({raw_expiry_str}) — 기한 경과 원료 사용 금지",
            ))

    # 원료 보관온도
    storage_temp_str = record.get("원료보관온도", "").strip()
    required_temp = record.get("원료보관기준온도", "").strip()
    if _present(storage_temp_str) and _present(required_temp):
        try:
            actual = float(re.sub(r"[°C℃도]", "", storage_temp_str))
            required = float(re.sub(r"[°C℃도이하]", "", required_temp))
            if actual > required:
                results.append(CheckResult(
                    rule_id="식품공전_보관온도",
                    law_name="식품의 기준 및 규격",
                    article="보관기준",
                    verdict=Verdict.FAIL,
                    reason=f"원료 보관온도 초과: 실측 {actual}°C > 기준 {required}°C",
                ))
        except ValueError:
            pass

    return results
