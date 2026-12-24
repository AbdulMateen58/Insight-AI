import re
from pathlib import Path
from fastapi import Header, HTTPException, status
from .config import settings

SESSION_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_\-]{8,64}$")


def validate_session_id(x_session_id: str = Header(default="default-session", alias="X-Session-ID")) -> str:
    """
    Validates and extracts the session identifier from the X-Session-ID header.
    Rejects malformed headers to prevent directory traversal.
    """
    if not SESSION_ID_PATTERN.match(x_session_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid X-Session-ID format. Must be 8-64 alphanumeric characters, underscores, or dashes."
        )
    return x_session_id


def get_session_dir(session_id: str) -> Path:
    """
    Safely resolves and returns the path to a session's isolated directory.
    Enforces that the directory must reside strictly within the base STORAGE_DIR.
    """
    base_dir = Path(settings.STORAGE_DIR).resolve()
    target_dir = (base_dir / session_id).resolve()

    if not target_dir.is_relative_to(base_dir):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Path traversal violation: session path escapes base storage boundary."
        )

    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir
