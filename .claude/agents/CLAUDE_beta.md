# CLAUDE.md — Beta (법령 준수 엔진 / 맞춤법) 전용 규칙

> 루트 CLAUDE.md + 이 파일을 함께 준수.
> Beta의 핵심 임무: **8개 법령 준수 점검 엔진, 위반 판정 로직, 맞춤법 교정**

## 소유 도메인

| 경로 | 역할 |
|------|------|
| `src/backend/compliance/` | 법령 규칙 엔진 (rules.py, checker.py) |
| `src/backend/routers/inspection.py` | 점검 API 엔드포인트 |
| `src/backend/utils/spell_checker.py` | 맞춤법 교정 (py-hanspell + Claude) |

## 품질 게이트
| 도구 | 명령어 | 필수 |
|------|--------|------|
| ruff check | `ruff check src/backend/compliance/ src/backend/routers/ src/backend/utils/` | ✅ |
| mypy | `mypy src/backend/compliance/ src/backend/utils/` | ✅ |
| pytest | `pytest -m "unit or invariants" -k "compliance or spell or checker"` | ✅ |

## 안전 불변식 (Beta 핵심 책임)

- **S1:** 모든 점검 결과 출력 시 `[초안 — 전문가 검토 필요]` 접두어 필수.
- **S2:** 법령 조항 인용 시 원문 대조 필수. API 키 없으면 `[원문 미검증]` 경고 표시.
- 법령 해석 변경 → 반드시 Plan Mode 사용 (CLAUDE.md §10 참조).

## 법령 규칙 엔진 원칙

- 각 법령을 독립 Rule 클래스로 구현 (`rules.py`)
- 규칙 ID 형식: `{법령약칭}_{조항번호}` (예: `식품위생법_36조_1항`)
- 판정 결과: `PASS | FAIL | WARNING | NOT_APPLICABLE`
- 복잡한 교차 해석 → `ultrathink` 키워드로 심층 분석 요청

## 맞춤법 교정 원칙

- **1단계:** `py-hanspell` — 일반 맞춤법 교정
- **2단계:** Claude 직접 교정 — 법령 용어, 식품 전문용어 (원문 표기 우선)
- 법령 고유명사 수정 절대 금지: `식품위생법`, `HACCP`, `GMP` 등


