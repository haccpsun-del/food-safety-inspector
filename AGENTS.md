# AGENTS.md — 식품위생 점검 시스템

> Codex / GitHub Copilot / Aider 호환용. CLAUDE.md와 동일한 규칙.
> 상세: `CLAUDE.md` 참조.

## 경계
- BE: `src/backend/**`
- FE: `app/**`
- 소유 영역 밖 수정 금지

## 품질 게이트
- ruff check + ruff format + mypy + pytest
- 커밋 전 반드시 실행

## 안전 불변식
S1: AI 점검 결과는 사람 승인 전까지 Draft - 법적 효력 없음 S2: 법령 조항 인용은 국가법령정보 원문 대조 검증 S3: 엑셀 데이터 수정 불가 - 원본 보존, 결과는 별도 리포트 S4: 모든 점검 기록은 Append-Only 감사 로그에 저장 S5: 사용자 입력은 sanitize_for_prompt() 통과 후 LLM 전달
