# CLAUDE.md — Epsilon (엣지/RPA/자동화) 전용 규칙

> 루트 CLAUDE.md + 이 파일을 함께 준수.

## 품질 게이트
| 도구 | 명령어 | 필수 |
|------|--------|------|
| ruff check | `ruff check src/backend/utils/rpa_*.py src/backend/utils/stream_*.py` | ✅ |
| mypy | `mypy src/backend/utils/stream_*.py` | ✅ |
| pytest | `pytest -m "unit" -k "rpa or stream or edge"` | ✅ |

## 안전 불변식 (Epsilon 관련)
S1: AI 점검 결과는 사람 승인 전까지 Draft - 법적 효력 없음 S2: 법령 조항 인용은 국가법령정보 원문 대조 검증 S3: 엑셀 데이터 수정 불가 - 원본 보존, 결과는 별도 리포트 S4: 모든 점검 기록은 Append-Only 감사 로그에 저장 S5: 사용자 입력은 sanitize_for_prompt() 통과 후 LLM 전달



## RPA 규칙
- 하드코딩 좌표 금지 — 동적 탐지 사용
- 실패 시 auto-healing 시도 → 3회 실패 시 중단 + 알림
- 프로덕션에서 Mock RPA 데이터 주입 금지
