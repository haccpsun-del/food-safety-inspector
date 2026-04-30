"""
식품위생 점검 시스템 — FastAPI Backend
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

logger = logging.getLogger("food-safety-inspector")
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
)

IS_PRODUCTION = os.getenv("IS_PRODUCTION", "false").lower() == "true"
ENABLE_TEST_ROUTES = os.getenv("TESTING", "0") == "1"


# ---------------------------------------------------------------------------
# CORS allow-list (B4/B5) — 공백 strip + scheme 검증 + 명시 methods
# ---------------------------------------------------------------------------
def _parse_origins(raw: str) -> list[str]:
    parsed: list[str] = []
    for o in raw.split(","):
        o = o.strip()
        if not o:
            continue
        if not o.startswith(("http://", "https://")):
            raise RuntimeError(f"ALLOWED_ORIGINS entry must use http(s):// scheme: {o!r}")
        parsed.append(o.rstrip("/"))
    if not parsed:
        parsed.append("http://localhost:3000")
    return parsed


ALLOWED_ORIGINS = _parse_origins(os.getenv("ALLOWED_ORIGINS", "http://localhost:3000"))

ALLOWED_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
ALLOWED_HEADERS = [
    "Authorization",
    "Content-Type",
    "X-Requested-With",
    "X-Idempotency-Key",
    "X-Request-Id",
]


@asynccontextmanager
async def lifespan(application: FastAPI):
    logger.info("식품위생 점검 시스템 starting up (prod=%s)", IS_PRODUCTION)
    yield
    logger.info("식품위생 점검 시스템 shutting down")


app = FastAPI(
    title="식품위생 점검 시스템 API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=ALLOWED_METHODS,
    allow_headers=ALLOWED_HEADERS,
)


# ---------------------------------------------------------------------------
# CSRF 방어 — httpOnly Cookie 사용 시 Origin 검증 필수
# ---------------------------------------------------------------------------
_CSRF_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@app.middleware("http")
async def csrf_origin_check(request: Request, call_next):
    """변경 요청(POST/PUT/DELETE)의 Origin 헤더를 ALLOWED_ORIGINS와 정확 매칭."""
    if request.method not in _CSRF_SAFE_METHODS:
        origin = (request.headers.get("origin") or "").rstrip("/")
        if origin and origin not in ALLOWED_ORIGINS and IS_PRODUCTION:
            return JSONResponse(status_code=403, content={"detail": "Origin 불일치"})
    return await call_next(request)


# ---------------------------------------------------------------------------
# 에러 핸들러 — 프로덕션에서 스택트레이스 노출 방지
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    error_id = uuid.uuid4().hex[:8]
    logger.error(
        "[%s] Unhandled: %s %s — %s",
        error_id,
        request.method,
        request.url.path,
        exc,
    )
    if IS_PRODUCTION:
        return JSONResponse(
            status_code=500,
            content={"detail": f"내부 서버 오류. (ref: {error_id})"},
        )
    return JSONResponse(status_code=500, content={"detail": f"[{error_id}] {exc!s}"})


# ---------------------------------------------------------------------------
# Health Check (B6) — readiness는 실제 의존성 ping
# ---------------------------------------------------------------------------
@app.get("/api/health")
async def health():
    """Liveness — 프로세스 살아있음만 확인."""
    return {"status": "ok", "service": "food-safety-inspector"}


async def _check_database() -> bool:
    """DB 연결 ping. DB 미설정 환경에서는 True(미사용)."""
    # TODO: 프로젝트별 DB ping 구현 (예: SQLAlchemy `SELECT 1`)
    # 기본값은 "미설정 = 통과" — 실제 DB 연결하면 False on fail 반환하도록 교체.
    return True


async def _check_redis() -> bool:
    """Redis 연결 ping. 미설정 환경에서는 True(미사용)."""
    # TODO: 프로젝트별 Redis ping 구현
    return True


@app.get("/api/health/ready")
async def health_ready():
    """Readiness — 실제 외부 의존성 상태를 반영. 하나라도 실패시 503."""
    checks = await asyncio.gather(
        _check_database(),
        _check_redis(),
        return_exceptions=True,
    )
    labels = ["database", "redis"]
    results: dict[str, str] = {}
    ok = True
    for label, result in zip(labels, checks, strict=True):
        if isinstance(result, BaseException):
            results[label] = f"error: {result!s}"
            ok = False
        elif not result:
            results[label] = "down"
            ok = False
        else:
            results[label] = "ok"
    body = {"status": "ready" if ok else "unready", "checks": results}
    return JSONResponse(status_code=200 if ok else 503, content=body)


# ---------------------------------------------------------------------------
# 테스트 전용 라우트 (B16) — TESTING=1 일 때만 노출. 프로덕션 차단.
# ---------------------------------------------------------------------------
if ENABLE_TEST_ROUTES and not IS_PRODUCTION:

    @app.get("/_test/trigger_error")
    async def _trigger_error():
        raise ValueError("intentional test error")
