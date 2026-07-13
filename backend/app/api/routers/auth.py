from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_db, require_full_admin, require_owner
from app.api.schemas import (
    AdminCreateRequest,
    AdminOut,
    AuditLogOut,
    ChangePasswordRequest,
    LoginRequest,
    SetupRequest,
    SetupStatusResponse,
    TokenResponse,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Admin, AdminAuditLog
from app.services.admin_roles import VALID_ROLES, normalize_role
from app.services.audit import log_admin_action

router = APIRouter(prefix="/auth", tags=["auth"])


async def admin_count(session: AsyncSession) -> int:
    result = await session.execute(select(func.count()).select_from(Admin))
    return int(result.scalar() or 0)


@router.get("/setup-status", response_model=SetupStatusResponse)
async def setup_status(session: AsyncSession = Depends(get_db)) -> SetupStatusResponse:
    return SetupStatusResponse(setup_required=await admin_count(session) == 0)


@router.post("/setup", response_model=TokenResponse)
async def initial_setup(body: SetupRequest, session: AsyncSession = Depends(get_db)) -> TokenResponse:
    if await admin_count(session) > 0:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Setup already completed")

    existing = await session.execute(select(Admin).where(Admin.username == body.username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")

    admin = Admin(username=body.username, password_hash=hash_password(body.password), role="owner")
    session.add(admin)
    await session.commit()

    token = create_access_token(admin.username)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, session: AsyncSession = Depends(get_db)) -> TokenResponse:
    if await admin_count(session) == 0:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Setup required")

    result = await session.execute(select(Admin).where(Admin.username == body.username))
    admin = result.scalar_one_or_none()
    if not admin or not verify_password(body.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(admin.username)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=AdminOut)
async def me(admin: Admin = Depends(get_current_admin)) -> AdminOut:
    return admin


@router.get("/admins", response_model=list[AdminOut])
async def list_admins(
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(require_full_admin),
) -> list[AdminOut]:
    result = await session.execute(select(Admin).order_by(Admin.created_at))
    return list(result.scalars().all())


@router.post("/admins", response_model=AdminOut)
async def create_admin(
    body: AdminCreateRequest,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(require_full_admin),
) -> AdminOut:
    existing = await session.execute(select(Admin).where(Admin.username == body.username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Username already taken")
    role = normalize_role(body.role or "admin")
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Role không hợp lệ")
    if role == "owner" and admin.role != "owner":
        raise HTTPException(status_code=403, detail="Chỉ owner mới tạo được tài khoản owner")
    row = Admin(username=body.username, password_hash=hash_password(body.password), role=role)
    session.add(row)
    await session.commit()
    await session.refresh(row)
    await log_admin_action(session, admin.username, "admin.create", body.username, commit=True)
    return row


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    session: AsyncSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> dict:
    if not verify_password(body.current_password, admin.password_hash):
        raise HTTPException(status_code=400, detail="Current password incorrect")
    admin.password_hash = hash_password(body.new_password)
    await session.commit()
    await log_admin_action(session, admin.username, "admin.change_password", "", commit=True)
    return {"ok": True}


@router.get("/audit-logs", response_model=list[AuditLogOut])
async def audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
    _: Admin = Depends(require_full_admin),
) -> list[AuditLogOut]:
    result = await session.execute(
        select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(limit)
    )
    return list(result.scalars().all())
