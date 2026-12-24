import pytest
from fastapi import HTTPException
from app.core.security import validate_session_id, get_session_dir


def test_validate_valid_session_id():
    """Valid UUID or alphanumeric session tokens should pass validation."""
    valid_id = "session_abcdef123_456"
    assert validate_session_id(valid_id) == valid_id


def test_validate_invalid_session_id():
    """Paths containing illegal traversal characters should be rejected with HTTP 400."""
    with pytest.raises(HTTPException) as exc_info:
        validate_session_id("../escaped_dir")
    assert exc_info.value.status_code == 400
    assert "Invalid X-Session-ID" in exc_info.value.detail

    with pytest.raises(HTTPException):
        validate_session_id("short")  # Too short (< 8 chars)


def test_get_session_dir_isolation(tmp_path, monkeypatch):
    """Session directories must be strictly created within the configured base path."""
    from app.core import config
    monkeypatch.setattr(config.settings, "STORAGE_DIR", str(tmp_path))

    session_id = "session_valid_12345"
    session_dir = get_session_dir(session_id)
    assert session_dir.exists()
    assert session_dir.is_relative_to(tmp_path)
