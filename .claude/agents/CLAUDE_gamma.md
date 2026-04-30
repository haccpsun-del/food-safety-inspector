# CLAUDE.md — Gamma (법령 API 연동 / 리포트 출력) 전용 규칙

> 루트 CLAUDE.md + 이 파일을 함께 준수.
> Gamma의 핵심 임무: **국가법령정보 API 연동, 점검 결과 리포트(엑셀/PDF) 생성**

## 소유 도메인

| 경로 | 역할 |
|------|------|
| `src/backend/integrations/law_api.py` | 국가법령정보 API 래퍼 |
| `src/backend/integrations/report.py` | 점검 결과 리포트 생성 (openpyxl/reportlab) |
| `src/backend/routers/report.py` | 리포트 다운로드 API |

**절대 금지:** Beta(`compliance/`), Alpha(`db/`, `etl/`) 영역 수정.

## 품질 게이트
| 도구 | 명령어 | 필수 |
|------|--------|------|
| ruff check | `ruff check src/backend/integrations/ src/backend/routers/report.py` | ✅ |
| mypy | `mypy src/backend/integrations/` | ✅ |
| pytest | `pytest -m "unit" -k "law_api or report or integration"` | ✅ |

## 안전 불변식 (Gamma 핵심 책임)

- **S2:** `law_api.py`에서 조항 조회 실패 시 반드시 오류 명시. 빈 응답을 "검증 완료"로 해석 금지.
- **S3:** 리포트 출력 시 원본 엑셀 데이터 변경 금지. 결과 파일은 `reports/` 디렉토리에만 저장.
- API 키(`LAW_OC`) 미설정 시 경고 메시지 포함 후 기능 제한 모드 동작.

## 법령 API 사용 원칙

- MCP: `korean-law-mcp` (`.claude/mcp.json` 설정됨)
- 직접 HTTP: `https://www.law.go.kr/DRF/lawService.do?OC={LAW_OC}&target=law&type=JSON`
- API 응답 캐시: 동일 조항 반복 조회 시 1시간 캐시 적용 (과도한 API 호출 방지)
- 법령 API 키 발급: https://open.law.go.kr (무료)

## 리포트 출력 원칙

- 형식: 엑셀(`.xlsx`, openpyxl) 우선, PDF(reportlab) 선택적 지원
- 출력 경로: `reports/YYYY-MM-DD_점검결과_{업체명}.xlsx`
- 필수 포함 항목: 점검 일시, 업체명, 법령별 결과, 위반 항목 상세, `[초안]` 워터마크
