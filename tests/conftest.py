import os
import tempfile
import pytest

@pytest.fixture
def app_env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-long-enough-for-tests")
    monkeypatch.setenv("CACHE_BACKEND", "memory")
    # Settings are loaded at import time; test modules patch settings directly.
