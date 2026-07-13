from __future__ import annotations

FULL_ACCESS_ROLES = frozenset({"owner", "admin"})
VIEWER_ROLE = "viewer"
VALID_ROLES = FULL_ACCESS_ROLES | {VIEWER_ROLE}

VIEWER_ALLOWED_PATH_PREFIXES = (
    "/api/auth/me",
    "/api/auth/login",
    "/api/auth/change-password",
    "/api/stats",
    "/api/system/resources",
    "/api/orders",
    "/api/ws",
)


def is_full_access(role: str) -> bool:
    return role in FULL_ACCESS_ROLES


def is_viewer(role: str) -> bool:
    return role == VIEWER_ROLE


def normalize_role(role: str | None) -> str:
    if role in VALID_ROLES:
        return role
    return "admin"
