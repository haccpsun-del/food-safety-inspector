#!/usr/bin/env python3
"""
scripts/lock_cleanup.py — .ai-sync/locks/ stale lock 자동 정리 (B13)

기동 조건:
  - SessionStart hook
  - `python scripts/lock_cleanup.py [--dry-run]` 수동 실행
  - cron / Task Scheduler

기준:
  - lock 파일 mtime이 STALE_SECONDS 이상 오래됐고 heartbeat 파일 동반 없음
  - 또는 heartbeat 파일이 HEARTBEAT_STALE_SECONDS 이상 갱신 안 됨

원자적 Lock 생성(B12)은 acquire_lock() 참조 — `os.open(O_CREAT|O_EXCL)`.
"""

from __future__ import annotations

import argparse
import errno
import json
import logging
import os
import sys
import time
import uuid
from pathlib import Path

LOCK_DIR = Path(".ai-sync/locks")
STALE_SECONDS = int(os.getenv("LOCK_STALE_SECONDS", "3600"))          # 1시간 (기본)
HEARTBEAT_STALE_SECONDS = int(os.getenv("LOCK_HEARTBEAT_STALE", "180"))  # 3분

logger = logging.getLogger("lock_cleanup")


def acquire_lock(
    target_file: str,
    agent: str,
    session_uuid: str | None = None,
    reason: str = "",
) -> Path:
    """원자적 Lock 생성. 이미 존재하면 FileExistsError.

    파일명: `{safe_target}_{agent}_{session_uuid}.lock`
    내용:  JSON {file, agent, session, acquired_ts, reason}
    """
    LOCK_DIR.mkdir(parents=True, exist_ok=True)
    sid = session_uuid or os.getenv("HEXA_SESSION_UUID") or uuid.uuid4().hex[:12]
    safe = target_file.replace("/", "__").replace("\\", "__")
    path = LOCK_DIR / f"{safe}_{agent}_{sid}.lock"

    # O_CREAT | O_EXCL → 경쟁 상황에서 원자적 생성 (race-free). 이미 있으면 EEXIST.
    fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        payload = {
            "file": target_file,
            "agent": agent,
            "session": sid,
            "acquired_ts": time.time(),
            "reason": reason,
        }
        os.write(fd, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    finally:
        os.close(fd)
    return path


def release_lock(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def is_stale(path: Path, now: float | None = None) -> bool:
    now = now or time.time()
    try:
        stat = path.stat()
    except OSError:
        return False

    # 기본: mtime 기반 stale
    if now - stat.st_mtime > STALE_SECONDS:
        return True

    # heartbeat 파일(`{lock}.hb`) 체크 — 있으면 heartbeat 기반
    hb = path.with_suffix(path.suffix + ".hb")
    if hb.exists():
        try:
            if now - hb.stat().st_mtime > HEARTBEAT_STALE_SECONDS:
                return True
        except OSError:
            return True
    return False


def cleanup(dry_run: bool = False) -> int:
    if not LOCK_DIR.exists():
        return 0
    removed = 0
    now = time.time()
    for lock in LOCK_DIR.glob("*.lock"):
        if is_stale(lock, now=now):
            logger.warning("stale lock: %s (dry_run=%s)", lock, dry_run)
            if not dry_run:
                try:
                    lock.unlink()
                    hb = lock.with_suffix(lock.suffix + ".hb")
                    if hb.exists():
                        hb.unlink()
                    removed += 1
                except OSError as exc:
                    logger.error("release fail %s: %s", lock, exc)
    return removed


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Cleanup stale locks in .ai-sync/locks/")
    parser.add_argument("--dry-run", action="store_true", help="log only, do not remove")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="[%(levelname)s] %(message)s",
    )
    removed = cleanup(dry_run=args.dry_run)
    print(f"removed={removed} dry_run={args.dry_run}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(_cli())
    except OSError as exc:
        if exc.errno == errno.EACCES:
            print(f"permission denied: {exc}", file=sys.stderr)
            sys.exit(2)
        raise
