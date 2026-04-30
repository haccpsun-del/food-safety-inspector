---
description: 식품위생 점검 시스템 Hexa-Swarm SOP — 에이전트 운영 초기화
---

# Hexa-Swarm SOP — 신규 프로젝트 에이전트 운영 초기화

> 사용자가 `/hexa-swarm-sop` 실행 시, 오케스트레이터가 아래 구조를 자동 생성한다.

## Phase 1: 디렉토리 구조 확인
```
.ai-sync/changelog/    ← Cross-Agent 변경 로그
.ai-sync/events/       ← 티켓 디렉토리
.agents/workflows/     ← SOP 문서
packages/contracts/    ← FE/BE 공유 타입
.claude/commands/      ← 커스텀 명령어
```

## Phase 2: 헌법 확인
- `CLAUDE.md` — 루트 공유 규칙 (경계, Git, 안전 불변식, FE UI)
- `src/backend/CLAUDE.md` — BE 전용 (품질게이트, 코드원칙, 자동화제한)
- `.cursorrules` — FE 전용 규칙
- `.ai-sync/RULES.md` — 멀티 에이전트 소유권/동기화

## Phase 3: 품질 게이트 검증
```bash
/quality-gate    # ruff → format → mypy → pytest
```

## Phase 4: 안전 불변식 검증
```bash
/security-audit  # S1~S6 코드 레벨 감사
```

## Phase 5: Cross-Agent Changelog 초기화
- `.ai-sync/changelog/BE_LATEST.md` 확인
- `.ai-sync/changelog/FE_LATEST.md` 확인

## Phase 6: 첫 티켓 발행
작업 지시가 오면:
1. BE 작업 → `.ai-sync/events/REQ_BE_*.md` 작성
2. FE 작업 → `.ai-sync/events/REQ_FE_*.md` 작성
3. 유저 승인 후 작업 시작
