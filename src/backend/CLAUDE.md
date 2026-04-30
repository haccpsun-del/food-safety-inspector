# Backend Rules — Claude Code 전용

> `src/backend/` 작업 시 자동 로드. 공유 규칙은 루트 `CLAUDE.md` 참조.

## 1. 품질 게이트 (Quality Gate)

| 도구 | 명령어 | 역할 |
|------|--------|------|
| **ruff** | `ruff check src/backend/` | 린트 + 보안 + 버그 탐지 |
| **ruff format** | `ruff format --check src/backend/` | 코드 포맷 (120자/줄) |
| **mypy** | `mypy src/backend/ --config-file pyproject.toml` | 타입 검사 |
| **pytest** | `cd src/backend && pytest` | 테스트 |

커밋 전 반드시 `ruff check` 실행.

## 2. 코드 원칙

- **타입 힌트** 필수 (새로 작성/수정 함수)
- **bare except 금지** → `except Exception as e:` + 로깅
- **매직 넘버 금지** → 상수 추출
- **import 순서** — stdlib → third-party → local
- **Pydantic 모델** — API 입출력은 `schemas.py` 정의

## 3. 안전 불변식

- **S1:** 모든 점검 결과에 `[초안 — 전문가 검토 필요]` 표시 필수
- **S2:** 법령 조항 인용 시 원문 대조. API 키 없으면 `[원문 미검증]` 경고 표시
- **S3:** 엑셀 원본 수정 금지 — `read_only=True` 필수
- **S4:** 감사 로그 `audit_log.jsonl` append-only — DELETE/UPDATE 금지
- **S5:** 사용자 입력은 `sanitize_for_prompt()` 통과 후 LLM 전달

## 4. 서버 실행

```bash
cd src/backend && python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
