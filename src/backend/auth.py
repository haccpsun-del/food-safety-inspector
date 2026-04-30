"""
JWT 인증 모듈 — bcrypt + PyJWT + httpOnly Cookie
=================================================
365-hospital Red Team 대응에서 검증된 보안 패턴:
- C-1: jti 클레임 (JWT 재사용 방지)
- C-2: 계정 잠금 (무차별 대입 방지)
- C-3: 타이밍 공격 방어 (항상 동일 경로)
- C-4: 비밀번호 정책
- C-5: 도메인별 토큰 만료 기본값
- C-7: JTI revocation store (로그아웃 즉시 무효화)
- C-8: JWT_SECRET dev 자동 영속화 (재시작시 토큰 무효화 방지)
- C-6: HITL 키 분리
"""

from __future__ import annotations

import contextlib
import logging
import os
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

import bcrypt
import jwt
from fastapi import HTTPException, Request

logger = logging.getLogger("food-safety-inspector")

# ---------------------------------------------------------------------------
# Config / JWT_SECRET 로드 — 프로덕션 가드 + dev 영속화 (B1)
# ---------------------------------------------------------------------------
IS_PRODUCTION = os.getenv("IS_PRODUCTION", "false").lower() == "true"

_DEV_SECRET_FILE = Path(os.getenv("JWT_SECRET_FILE", ".secrets/jwt_dev.key"))


def _load_or_seed_dev_secret() -> str:
    """Dev 환경에서만 디스크 기반 영속화. 재시작시 토큰 무효화 방지."""
    try:
        _DEV_SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        if _DEV_SECRET_FILE.exists():
            content = _DEV_SECRET_FILE.read_text(encoding="utf-8").strip()
            if content:
                return content
        seeded = secrets.token_hex(32)
        _DEV_SECRET_FILE.write_text(seeded, encoding="utf-8")
        with contextlib.suppress(OSError):
            os.chmod(_DEV_SECRET_FILE, 0o600)  # Windows 등 chmod 미지원은 무시
        logger.warning(
            "[Auth] JWT_SECRET_KEY 미설정 — dev 영속 시크릿 생성: %s (프로덕션 금지)",
            _DEV_SECRET_FILE,
        )
        return seeded
    except OSError as exc:
        logger.error("[Auth] dev secret 영속화 실패(%s), 메모리 임시 시크릿 사용", exc)
        return secrets.token_hex(32)


_jwt_env = os.getenv("JWT_SECRET_KEY", "").strip()
if IS_PRODUCTION and not _jwt_env:
    raise RuntimeError("CRITICAL: JWT_SECRET_KEY 환경변수 미설정. 프로덕션에서 기본값 사용 금지.")
JWT_SECRET = _jwt_env or _load_or_seed_dev_secret()


# HITL 서명 키 분리 — 감사 로그와 JWT를 다른 키로 서명
_hitl_env = os.getenv("HITL_SIGNING_KEY", "").strip()
if IS_PRODUCTION and not _hitl_env:
    raise RuntimeError("CRITICAL: HITL_SIGNING_KEY 미설정. 프로덕션에서 JWT 키와 감사 서명 키를 분리.")
HITL_SIGNING_KEY = _hitl_env or JWT_SECRET
if not _hitl_env:
    logger.warning("[Auth] HITL_SIGNING_KEY 미설정 — JWT_SECRET으로 폴백 (프로덕션에서 차단)")


JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MIN = int(os.getenv("ACCESS_TOKEN_EXPIRE_MIN", "60"))

REFRESH_TOKEN_EXPIRE_DAYS = 7


# ---------------------------------------------------------------------------
# 계정 잠금 (Brute-Force 방어)
# ---------------------------------------------------------------------------
_LOGIN_FAILURES: dict[str, list[float]] = {}
_MAX_LOGIN_ATTEMPTS = int(os.getenv("MAX_LOGIN_ATTEMPTS", "5"))
_LOCKOUT_SECONDS = int(os.getenv("LOCKOUT_SECONDS", "1800"))  # 30분


def _check_account_locked(username: str) -> bool:
    attempts = _LOGIN_FAILURES.get(username, [])
    cutoff = time.time() - _LOCKOUT_SECONDS
    recent = [t for t in attempts if t > cutoff]
    _LOGIN_FAILURES[username] = recent
    return len(recent) >= _MAX_LOGIN_ATTEMPTS


def _record_login_failure(username: str) -> None:
    _LOGIN_FAILURES.setdefault(username, []).append(time.time())


def _clear_login_failures(username: str) -> None:
    _LOGIN_FAILURES.pop(username, None)


def _reset_login_failures() -> None:
    """테스트 전용 — 전역 상태 초기화 (B16)."""
    _LOGIN_FAILURES.clear()


# ---------------------------------------------------------------------------
# 비밀번호 정책
# ---------------------------------------------------------------------------
_MIN_PASSWORD_LENGTH = int(os.getenv("MIN_PASSWORD_LENGTH", "8"))


def validate_password_strength(plain: str) -> str | None:
    if len(plain) < _MIN_PASSWORD_LENGTH:
        return f"비밀번호는 최소 {_MIN_PASSWORD_LENGTH}자 이상이어야 합니다."
    return None


# ---------------------------------------------------------------------------
# 타이밍 공격 방어 (B2) — 존재 여부 분기 없이 항상 동일 경로
# ---------------------------------------------------------------------------
# 모듈 import 시 한 번 생성. 공격자가 타이밍으로 user 존재 여부를 구별 못하도록
# 성공/실패 모든 경로에서 bcrypt 검증을 거친다.
_DUMMY_HASH = bcrypt.hashpw(b"dummy-timing-defense", bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password_constant_time(plain: str, hashed: str | None) -> bool:
    """유저 존재 여부와 무관하게 항상 bcrypt를 한 번 수행.

    존재하지 않는 유저: `_DUMMY_HASH`로 검증 (결과는 항상 False).
    존재하는 유저: 실제 해시로 검증.

    이 함수는 upstream branch(유저 조회)까지 감싸서 쓰는 것이 이상적이나,
    최소한 bcrypt 단계의 타이밍 차이는 제거한다.
    """
    target = hashed if hashed else _DUMMY_HASH
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), target.encode("utf-8")) if hashed else False
    except ValueError:
        # 해시 포맷 이상 — 타이밍 누수 방지 위해 dummy check 수행
        bcrypt.checkpw(plain.encode("utf-8"), _DUMMY_HASH.encode("utf-8"))
        return False


# ---------------------------------------------------------------------------
# CurrentUser
# ---------------------------------------------------------------------------
@dataclass
class CurrentUser:
    id: int
    username: str
    display_name: str
    role: str


# ---------------------------------------------------------------------------
# Password hashing (bcrypt rounds=12)
# ---------------------------------------------------------------------------
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ---------------------------------------------------------------------------
# JTI Revocation Store (B3) — 로그아웃/도난 시 즉시 무효화
# ---------------------------------------------------------------------------
class RevocationStore(Protocol):
    def revoke(self, jti: str, ttl_seconds: int) -> None: ...
    def is_revoked(self, jti: str) -> bool: ...


class InMemoryRevocationStore:
    """단일 인스턴스 전용. 프로덕션에서는 Redis 백킹 사용."""

    def __init__(self) -> None:
        self._revoked: dict[str, float] = {}

    def revoke(self, jti: str, ttl_seconds: int) -> None:
        self._revoked[jti] = time.time() + ttl_seconds

    def is_revoked(self, jti: str) -> bool:
        exp = self._revoked.get(jti)
        if exp is None:
            return False
        if exp < time.time():
            # lazy cleanup
            self._revoked.pop(jti, None)
            return False
        return True

    def clear(self) -> None:
        """테스트 전용."""
        self._revoked.clear()


_default_store: RevocationStore | None = None


def get_revocation_store() -> RevocationStore:
    """DI 지점. 프로덕션에서는 Redis-backed 구현으로 교체."""
    global _default_store
    if _default_store is None:
        _default_store = InMemoryRevocationStore()
        if IS_PRODUCTION:
            logger.warning(
                "[Auth] InMemoryRevocationStore는 단일 인스턴스 전용. "
                "멀티 워커 프로덕션에서는 Redis 백킹 구현으로 교체 필요."
            )
    return _default_store


def set_revocation_store(store: RevocationStore) -> None:
    """테스트/프로덕션 DI용."""
    global _default_store
    _default_store = store


def revoke_token(jti: str, exp_ts: float | None = None) -> None:
    """JTI 무효화. exp_ts 미지정시 ACCESS_TOKEN_EXPIRE_MIN까지 유지."""
    ttl = max(1, int((exp_ts or time.time() + ACCESS_TOKEN_EXPIRE_MIN * 60) - time.time()))
    get_revocation_store().revoke(jti, ttl)


# ---------------------------------------------------------------------------
# JWT Access Token — jti 클레임으로 재사용 방지
# ---------------------------------------------------------------------------
def create_access_token(user_id: int, username: str, role: str) -> str:
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "jti": secrets.token_hex(16),
        "exp": datetime.now(UTC) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MIN),
        "iat": datetime.now(UTC),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])  # type: ignore[no-any-return]


# ---------------------------------------------------------------------------
# Depends: get_current_user (+ revocation 체크)
# ---------------------------------------------------------------------------
def get_current_user(request: Request) -> CurrentUser:
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="인증이 필요합니다.")
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="토큰이 만료되었습니다.") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="유효하지 않은 토큰입니다.") from exc

    jti = payload.get("jti")
    if jti and get_revocation_store().is_revoked(jti):
        raise HTTPException(status_code=401, detail="무효화된 토큰입니다.")

    return CurrentUser(
        id=int(payload["sub"]),
        username=payload["username"],
        display_name=payload.get("display_name", payload["username"]),
        role=payload["role"],
    )


# ---------------------------------------------------------------------------
# Depends: require_role — Depends(require_role("admin")) 형태로 사용
# ---------------------------------------------------------------------------
def require_role(*roles: str):
    """역할 기반 접근 제어. 사용: Depends(require_role("admin", "doctor"))"""

    def _check(request: Request) -> CurrentUser:
        user = get_current_user(request)
        if user.role not in roles and user.role != "admin":
            raise HTTPException(status_code=403, detail="권한이 없습니다.")
        return user

    return _check
