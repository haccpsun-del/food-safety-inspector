# .ai-sync/contracts/ — FE ↔ BE API 계약 (canonical)

> 위치 이전 기록: 이전 `packages/contracts/`에 있던 내용이 여기로 이동(B18).
> 멀티에이전트 환경에서 계약은 `.ai-sync/` 하위에 있어야 모든 에이전트가 동일한 소스를 본다.

## 파일
- `openapi.yaml` — FastAPI `app.openapi()` → `scripts/gen_openapi.py`가 생성
- `types.ts` — `openapi-typescript openapi.yaml -o types.ts` 로 생성
- FE는 `import type {...} from "@/contracts/types"` 로 참조

## 쓰기 권한 (계약 드리프트 방지)
- **Orchestrator 전용.** 개별 BE/FE 에이전트는 직접 수정 금지.
- BE 에이전트는 변경 제안을 `.ai-sync/events/CONTRACT_PROPOSAL_{date}_{slug}.md`에 append-only로 기록.
- `scripts/swarm/contract_writer.py`가 제안을 순차 병합 후 `openapi.yaml` + `types.ts`를 커밋.

## CI 가드
- `.github/workflows/contracts-drift.yml`: PR마다 openapi 재생성 후 diff 검사. drift 발견시 병합 차단.

## 규칙
- TypeScript 타입 정의만. 실행 코드 금지.
- 파기적 변경은 semver major 범프 + ADR 필수.
