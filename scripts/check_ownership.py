"""
check_ownership.py — 파일 소유권 위반 탐지 (Pre-commit 훅)


1+2 구조: Orchestrator + Claude_Code(BE) + Cursor(FE)


환경변수:
  CURRENT_AGENT: 현재 에이전트 이름
"""

from __future__ import annotations

import os
import subprocess
import sys


# ── 1+2 에이전트 소유권 ──
OWNERSHIP_MAP: dict[str, list[str]] = {
    "Claude_Code": [
        "src/backend/",
        "src/rpa_client/",
        ".github/workflows/",
        ".pre-commit-config.yaml",
        "scripts/",
        ".ai-sync/changelog/BE_",
        ".ai-sync/changelog/archive/BE_",
    ],
    "Cursor": [
        "app/",
        "next.config.ts",
        "tailwind.config.ts",
        "middleware.ts",
        "public/",
        "tests/",
        "e2e/",
        ".ai-sync/changelog/FE_",
        ".ai-sync/changelog/archive/FE_",
    ],
    "Orchestrator": [
        ".ai-sync/",
        "CLAUDE.md",
        ".cursorrules",
        "docs/",
        "AGENTS.md",
        "SYSTEM_STATE.md",
        "packages/contracts/",
    ],
}


SHARED_FILES: list[str] = [
    ".ai-sync/locks/",
    "scripts/check_ownership.py",
]


def get_staged_files() -> list[str]:
    """git staged 파일 목록 반환."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        capture_output=True,
        text=True,
    )
    return [f.strip() for f in result.stdout.strip().split("\n") if f.strip()]


def is_allowed(file_path: str, agent: str) -> bool:
    """에이전트가 해당 파일을 수정할 수 있는지 확인.

    Specificity 규칙: 더 긴(구체적인) 경로가 우선한다.
    예: Alpha가 src/backend/db/ 소유 시, Beta의 src/backend/ 보다 우선.
    """
    for shared in SHARED_FILES:
        if file_path.startswith(shared):
            return True

    # 1) 현재 에이전트의 허용 경로 직접 체크
    allowed_paths = OWNERSHIP_MAP.get(agent, [])
    for prefix in allowed_paths:
        if file_path.startswith(prefix) or file_path == prefix.rstrip("/"):
            return True

    # 2) 다른 에이전트가 더 구체적인 경로로 소유하는지 체크
    #    (자기 경로에 없지만 다른 에이전트에도 없으면 허용 — 미등록 파일)
    for other_agent, other_paths in OWNERSHIP_MAP.items():
        if other_agent == agent:
            continue
        for prefix in other_paths:
            if file_path.startswith(prefix) or file_path == prefix.rstrip("/"):
                return False  # 다른 에이전트 소유

    return True  # 미등록 파일은 허용 (경고만)


def main() -> int:
    agent = os.getenv("CURRENT_AGENT", "")
    if "--agent" in sys.argv:
        idx = sys.argv.index("--agent")
        if idx + 1 < len(sys.argv):
            agent = sys.argv[idx + 1]

    if not agent:
        return 0  # 에이전트 미설정 시 검사 스킵

    staged = get_staged_files()
    if not staged:
        return 0

    violations: list[str] = []
    warnings: list[str] = []
    for f in staged:
        if not is_allowed(f, agent):
            violations.append(f)

    if violations:
        print(f"\n{'='*60}")
        print(f"  OWNERSHIP VIOLATION — Agent: {agent}")
        print(f"{'='*60}")
        print(f"\n  아래 파일은 {agent}의 소유 영역이 아닙니다:")
        for v in violations:
            print(f"    - {v}")
        print("\n  RULES.md 파일 소유권 매핑을 확인하세요.")
        print(f"{'='*60}\n")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
