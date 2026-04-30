# CLAUDE.md — Alpha (엑셀 파싱 / 데이터) 전용 규칙

> 루트 CLAUDE.md + 이 파일을 함께 준수.
> Alpha의 핵심 임무: **엑셀 서류 파싱, 점검 기록 저장, 감사 로그 관리**

## 소유 도메인

| 경로 | 역할 |
|------|------|
| `src/backend/etl/` | 엑셀 파싱 (openpyxl/pandas) |
| `src/backend/db/` | SQLite/DB 스키마, 마이그레이션 |
| `src/backend/schemas.py` | Pydantic 데이터 모델 |

**절대 금지:** `src/backend/compliance/`, `src/backend/integrations/` 수정 (Beta·Gamma 영역)

## 품질 게이트
| 도구 | 명령어 | 필수 |
|------|--------|------|
| ruff check | `ruff check src/backend/db/ src/backend/etl/ src/backend/schemas.py` | ✅ |
| mypy | `mypy src/backend/db/ src/backend/schemas.py` | ✅ |
| pytest | `pytest -m "unit" -k "db or etl or schema or excel"` | ✅ |

## 안전 불변식 (Alpha 핵심 책임)

- **S3:** 엑셀 원본 파일 절대 수정 금지. `excel_parser.py`는 read-only로만 파일 열기.
- **S4:** `audit_log.jsonl`은 append-only. INSERT만 허용, DELETE/UPDATE 코드 작성 금지.
- 감사 테이블 `DROP/ALTER` 금지.
- DB 연결 시 반드시 `PRAGMA journal_mode=WAL` 설정.

## 엑셀 파싱 원칙

- 파일 열기: `openpyxl.load_workbook(path, read_only=True, data_only=True)`
- 셀 값 전처리: `str(cell.value).strip()` 후 `sanitize_for_prompt()` 적용 (S5)
- 빈 셀 처리: `None` → `""` 변환 (NullPointerError 방지)
- 지원 형식: `.xlsx`, `.xls`, `.csv`

## Changelog 의무
- 스키마 변경 시 `SYSTEM_STATE.md` 섹션 1 갱신
- Lock 획득 후 갱신: `.ai-sync/locks/SYSTEM_STATE_Alpha.lock`
