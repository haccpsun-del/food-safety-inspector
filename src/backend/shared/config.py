"""
shared/config.py — 환경변수 중앙 관리 (Pydantic BaseSettings)
============================================================
모든 환경변수는 이 파일의 `settings` 싱글턴을 통해서만 접근한다.
직접 `os.getenv()` 분산 호출 금지 (RLS/암호화 키 유실 방지).
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_origins_csv(raw: str) -> list[str]:
    """콤마 구분 + 공백 strip + scheme 검증."""
    out: list[str] = []
    for v in raw.split(","):
        v = v.strip().rstrip("/")
        if not v:
            continue
        if not v.startswith(("http://", "https://")):
            raise ValueError(f"ALLOWED_ORIGINS entry must use http(s):// scheme: {v!r}")
        out.append(v)
    return out


class Settings(BaseSettings):
    """환경 설정 — 필드 단위 검증 + nested."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── 서버 ──
    is_production: bool = Field(default=False, alias="IS_PRODUCTION")
    # 원시 CSV 문자열로 저장(pydantic-settings가 list 자동 JSON 디코드 시도하는 것 방지).
    # 소비는 `allowed_origins` computed property 경유.
    allowed_origins_raw: str = Field(
        default="http://localhost:3000",
        alias="ALLOWED_ORIGINS",
    )
    be_port: int = Field(default=8000, alias="BE_PORT")
    fe_port: int = Field(default=3000, alias="FE_PORT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def allowed_origins(self) -> list[str]:
        return _parse_origins_csv(self.allowed_origins_raw)

    # ── 인증 ──
    # 주의: auth.py가 자체 로드(+프로덕션 가드). 여기서는 단순 노출.
    jwt_secret_key: str = Field(default="", alias="JWT_SECRET_KEY")
    access_token_expire_min: int = Field(
        default=(30 if "general" == "medical" else 15 if "general" == "finance" else 60),
        alias="ACCESS_TOKEN_EXPIRE_MIN",
    )
    max_login_attempts: int = Field(default=5, alias="MAX_LOGIN_ATTEMPTS")
    lockout_seconds: int = Field(default=1800, alias="LOCKOUT_SECONDS")
    min_password_length: int = Field(default=8, alias="MIN_PASSWORD_LENGTH")

    # ── DB ──
    database_url: str = Field(default="", alias="DATABASE_URL")
    redis_url: str = Field(default="", alias="REDIS_URL")

    # ── 암호화 / 감사 ──
    
    audit_hmac_key: str = Field(default="", alias="AUDIT_HMAC_KEY")
    hitl_signing_key: str = Field(default="", alias="HITL_SIGNING_KEY")

    # ── LLM / 외부 ──
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_provider: str = Field(default="anthropic", alias="LLM_PROVIDER")
    llm_model: str = Field(default="claude-sonnet-4-5", alias="LLM_MODEL")
    llm_max_cost_usd_per_session: float = Field(default=5.0, alias="LLM_MAX_COST_USD_PER_SESSION")

    # ── 관측성 ──
    sentry_dsn: str = Field(default="", alias="SENTRY_DSN")

    @field_validator("allowed_origins_raw")
    @classmethod
    def _eager_validate_origins(cls, v: str) -> str:
        # 저장 전에 파싱 검증을 수행해 즉시 에러 발생 (test_invalid_origin_scheme_rejected 요구).
        _parse_origins_csv(v)
        return v

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, v: str) -> str:
        v_upper = v.upper()
        if v_upper not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"Invalid LOG_LEVEL: {v!r}")
        return v_upper


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """싱글턴 접근자. 테스트에서는 `get_settings.cache_clear()` 후 monkeypatch.

    주의: 모듈 import 시점에 평가하지 않는다 (import 순서/테스트 env 주입 문제 방지).
    호출부는 `from shared.config import get_settings; s = get_settings()` 패턴 사용.
    """
    return Settings()
