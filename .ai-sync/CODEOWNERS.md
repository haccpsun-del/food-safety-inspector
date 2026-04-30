# CODEOWNERS — 식품위생 점검 시스템 파일 소유권 매핑

> 한 파일은 오직 한 에이전트만 수정할 수 있다.


## Claude Code (BE 전체)
```
WRITE:
  src/backend/          ← 전체 백엔드
  src/rpa_client/       ← RPA 클라이언트
  .github/workflows/    ← CI/CD
  scripts/              ← 유틸리티 스크립트
  .pre-commit-config.yaml

READ-ONLY:
  app/                  ← FE 코드 (읽기만)
  packages/contracts/   ← 공유 타입 (읽기만)
```

## Cursor (FE 전체)
```
WRITE:
  app/                  ← 전체 프론트엔드
  tests/                ← FE 테스트
  e2e/                  ← E2E 테스트
  next.config.ts
  middleware.ts

READ-ONLY:
  src/backend/          ← BE 코드 (읽기만)
  packages/contracts/   ← 공유 타입 (읽기만)
```

## Orchestrator (공유)
```
WRITE:
  CLAUDE.md, .cursorrules, AGENTS.md
  .ai-sync/
  packages/contracts/
  SYSTEM_STATE.md
  docs/
```


