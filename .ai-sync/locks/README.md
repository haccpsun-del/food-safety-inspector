# .ai-sync/locks/ — 공유 파일 동시 수정 방지 (B12/B13)

> 공유 파일(`SYSTEM_STATE.md`, `.ai-sync/contracts/*`, `.ai-sync/RULES.md` 등)
> 수정 전 원자적으로 Lock 획득. 경쟁 상황에서 race-free.

## 왜 파일 lock 인가
- git은 작업 디렉토리 경합을 직접 해결하지 않음.
- 여러 에이전트가 병렬로 `openapi.yaml` 을 수정하면 무음 덮어쓰기 위험.
- Lock 파일은 **의도를 선언**하는 공개 신호.

## 원자적 Lock 프로토콜

### 1. 획득 (race-free)
스크립트에서:
```python
from scripts.lock_cleanup import acquire_lock
path = acquire_lock("SYSTEM_STATE.md", agent="Beta", reason="add /users endpoint")
```

쉘에서:
```bash
# set -C (noclobber) 로 원자적 생성. 실패시 바로 exit.
set -C
: > ".ai-sync/locks/SYSTEM_STATE_Beta_${HEXA_SESSION_UUID}.lock"
```

### 2. 해제
```python
release_lock(path)
```
또는
```bash
rm ".ai-sync/locks/SYSTEM_STATE_Beta_${HEXA_SESSION_UUID}.lock"
```

### 3. Heartbeat (선택)
장시간 작업시 `{lock}.hb` 파일을 60s마다 `touch` — cleanup이 살아있음을 인식.
`scripts/swarm/heartbeat.py` 가 자동 수행(Pillar 2).

### 4. Stale Cleanup (B13)
다음 중 하나면 stale → 자동 제거:
- lock mtime 이 `LOCK_STALE_SECONDS`(기본 3600s) 이상 경과
- heartbeat 파일이 `LOCK_HEARTBEAT_STALE`(기본 180s) 이상 갱신 안됨

실행:
- **자동**: SessionStart hook이 `python scripts/lock_cleanup.py` 호출
- **수동**: `python scripts/lock_cleanup.py --dry-run -v`

## 파일명 규약
`{safe_target}_{agent}_{session_uuid}.lock`
- `safe_target`: `/` `\` 를 `__`로 치환
- `session_uuid`: 세션 UUID. 다른 세션은 개입 불가.

## 대상 파일 (v2 확장)
| 파일 | 이유 |
|------|------|
| `SYSTEM_STATE.md` | FE/BE 양쪽 수정 가능 — 충돌 위험 |
| `.ai-sync/contracts/openapi.yaml` | 공유 API 스펙 — Orchestrator 전용 쓰기, 제안은 events/ |
| `.ai-sync/contracts/types.ts` | 코드생성 결과 — 수동 수정 금지 |
| `.ai-sync/RULES.md` | 규칙 변경은 전체 에이전트에 영향 |
| `.ai-sync/CODEOWNERS.md` | 소유권 지도 — 분쟁 소지 |
