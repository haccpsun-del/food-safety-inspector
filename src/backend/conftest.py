"""
conftest.py — pytest 공유 fixture
- TestClient + admin JWT 자동 주입
- 테스트 간 인메모리 상태 격리 (B16: _LOGIN_FAILURES + revocation store)
- TESTING=1 을 통해 main.py가 /_test/trigger_error 등 테스트 라우트 노출
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator

# --- PYTHONPATH 보강 (B8) -----------------------------------------------------
# `src/backend/` 하위에서 테스트를 실행할 때 `from auth import ...` 류 import가
# 동작하도록 backend 루트를 sys.path 앞에 추가. pytest.ini_options.pythonpath와
# 이중 안전망.
_BACKEND_ROOT = Path(__file__).resolve().parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

# 테스트 시그널 — main.py의 /_test/* 라우트 활성화
os.environ.setdefault("TESTING", "1")
os.environ.setdefault("IS_PRODUCTION", "false")

from fastapi.testclient import TestClient  # noqa: E402

import auth  # noqa: E402
from auth import InMemoryRevocationStore, create_access_token, set_revocation_store  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    """FastAPI TestClient — admin JWT 쿠키 자동 설정."""
    c = TestClient(app, raise_server_exceptions=False)
    token = create_access_token(user_id=1, username="test_admin", role="admin")
    c.cookies.set("access_token", token)
    return c


@pytest.fixture(autouse=True)
def _reset_in_memory_stores() -> Iterator[None]:
    """테스트 간 상태 격리 — 전역 dict/set 초기화."""
    auth._reset_login_failures()
    fresh_store = InMemoryRevocationStore()
    set_revocation_store(fresh_store)
    yield
    auth._reset_login_failures()
    fresh_store.clear()
