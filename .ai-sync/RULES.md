# ⛔ 식품위생 점검 시스템 멀티 에이전트 헌법 (RULES.md)

## 핵심 원칙: 파일 단위 배타적 소유권

**한 파일은 오직 한 에이전트만 수정할 수 있다.**


## 에이전트 구조: 1+2 (Lean)

> BE 파일 200개 미만의 프로젝트에 최적. 에이전트를 늘리는 것보다
> 한 에이전트의 컨텍스트 품질을 높이는 게 코드 품질에 직결된다.

| 코드명 | 역할 | 소유 영역 |
|--------|------|----------|
| 👑 **Orchestrator** | 코드 리뷰, 티켓 생성, 아키텍처 설계 | `.ai-sync/`, `CLAUDE.md`, `docs/`, `.ai-sync/contracts/` |
| 🖥️ **Claude Code** | BE 전체 구현 + 테스트 | `src/backend/**`, `.github/workflows/`, `scripts/` |
| 🎨 **Cursor** | FE 전체 구현 + 디버그 | `app/**`, `next.config.ts`, `public/`, `tests/`, `e2e/` |

### 워크플로우
```
1. Orchestrator: 코드 리뷰 → 원인 분석 → API 계약 확정
2. Orchestrator: REQ_BE_*.md + REQ_FE_*.md 티켓 생성
3. Claude Code: FE_CURRENT.md 읽기 → BE 티켓 실행 → BE_CURRENT.md 갱신
4. Cursor: BE_CURRENT.md 읽기 → FE 티켓 실행 → 디버그 → FE_CURRENT.md 갱신
5. Orchestrator: 양쪽 결과 확인 → 다음 사이클
```

### 보안 감사 (주기적)
Delta_Security를 상시 에이전트가 아닌 **주기적 감사 도구**로 실행:
```
릴리즈 전 또는 주 1회: /security-audit 실행 → .ai-sync/audit/ 보고서 생성
```


## 충돌 발생 시 프로토콜

1. 실수로 다른 에이전트의 파일을 수정한 경우 → 즉시 `git checkout -- <파일>` 되돌림
2. 양쪽 모두 필요로 하는 공유 인터페이스 → `schemas.py`에 정의, 나머지가 import
3. 해결 불가능한 의존성 → 작업 중단 후 Orchestrator에 보고


## 🔐 공유 파일 Lock 메커니즘 (원자적, B12/B13)

> **SYSTEM_STATE.md, .ai-sync/contracts/ 등 공유 파일 수정 시 반드시 원자적 Lock 획득.**

```python
# Python (권장): O_EXCL 기반 race-free
from scripts.lock_cleanup import acquire_lock, release_lock
path = acquire_lock("SYSTEM_STATE.md", agent="Beta", reason="add /users")
try:
    ...  # 수정 작업
finally:
    release_lock(path)
```

```bash
# 쉘: set -C (noclobber) 사용. 그냥 echo > file 은 race 유발 금지.
set -C
: > ".ai-sync/locks/SYSTEM_STATE_Beta_${HEXA_SESSION_UUID}.lock"
```

- 파일명: `{target}_{agent}_{session_uuid}.lock`
- Stale cleanup: SessionStart hook이 `python scripts/lock_cleanup.py` 실행 (mtime>1h 또는 heartbeat>3min)
- 상세: `.ai-sync/locks/README.md`


## Cross-Agent Changelog 프로토콜 (Append 방식)

### 파일 구조
```
.ai-sync/changelog/
├── BE_CURRENT.md            ← 최신 BE changelog (덮어쓰기)
├── FE_CURRENT.md            ← 최신 FE changelog (덮어쓰기)
└── archive/                ← 날짜별 누적 보관 (삭제 금지)
    ├── BE_2026-03-10.md
    └── FE_2026-03-09.md
```

### 프로토콜
| 시점 | BE (Claude Code) | FE (Cursor) |
|------|------------------|-------------|
| 작업 시작 전 | `FE_CURRENT.md` 읽기 | `BE_CURRENT.md` 읽기 |
| 작업 완료 후 | ① `archive/BE_{날짜}.md` 복사 ② `BE_CURRENT.md` 갱신 | ① `archive/FE_{날짜}.md` 복사 ② `FE_CURRENT.md` 갱신 |

> **규칙**: LATEST를 덮어쓰기 전에 반드시 `archive/`에 날짜 파일로 복사한다.

## 컨텍스트 메모리 시스템

### 작업 시작 시 필수 읽기 (5파일, 순서대로)
1. `SYSTEM_STATE.md` — 현재 프로젝트 상태
2. `.ai-sync/CODEOWNERS.md` — 파일 소유권
3. `.ai-sync/changelog/{상대편}_CURRENT.md` — 상대 에이전트 변경사항
4. `.ai-sync/SESSION_HANDOFF.md` — 이전 세션 인수인계
5. `.ai-sync/ARCHITECTURE_DECISIONS.md` — ADR 기록

### 작업 완료 시 필수 갱신 (3파일)
1. `.ai-sync/changelog/{자신}_CURRENT.md` — 변경사항
2. `.ai-sync/SESSION_HANDOFF.md` — 다음 세션 인수인계
3. `SYSTEM_STATE.md` — 주요 변경 시만

## 소유권 위반 자동 탐지

`CURRENT_AGENT` 환경변수를 설정하면 pre-commit 훅에서 소유 영역 밖 수정을 차단합니다.

```bash
export CURRENT_AGENT=Claude_Code   # 또는 Cursor
git commit -m "..."                # check-ownership 훅이 자동 검사
```
