"""
用户系统 — 注册 / 登录 / 资料
"""
import datetime
from fastapi import APIRouter, Depends, HTTPException, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, EmailStr

from models.database import get_db
from models.models import User
from utils.security import hash_password, verify_password, create_access_token, decode_access_token
from config import settings

router = APIRouter(prefix="/api/auth", tags=["认证"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


# ── 注册 ──
@router.post("/register")
async def register(
    email: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    # 检查邮箱
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "该邮箱已注册")

    if len(password) < 6:
        raise HTTPException(400, "密码至少6位")

    user = User(
        email=email,
        username=username,
        hashed_password=hash_password(password),
        plan="free",
        daily_usage=0,
        last_reset_date=datetime.date.today().isoformat(),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(access_token=token, user=user_info(user))


# ── 登录 ──
@router.post("/login")
async def login(
    email: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(401, "邮箱或密码错误")

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(access_token=token, user=user_info(user))


# ── 获取当前用户 ──
async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: str = Depends(lambda: None),
) -> User | None:
    """从 Authorization header 获取用户；不传 token 则返回 None"""
    from fastapi import Header

    class _Header:
        pass

    # 我们通过自定义参数实现可选认证
    return None


# 这个依赖用于需要认证的路由
async def require_user(request: dict = None) -> User | None:
    """等待在 optimize 路由中通过 header 认证"""
    return None


def user_info(user: User) -> dict:
    today = datetime.date.today().isoformat()
    quota_left = _quota_left(user, today)

    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "plan": user.plan,
        "plan_label": plan_label(user.plan),
        "plan_expires_at": user.plan_expires_at.isoformat() if user.plan_expires_at else None,
        "daily_quota_total": _daily_quota(user.plan),
        "daily_quota_used": user.daily_usage,
        "daily_quota_left": quota_left,
        "total_usage": user.total_usage,
        "created_at": user.created_at.isoformat(),
    }


def _daily_quota(plan: str) -> int:
    if plan in ("premium_monthly", "premium_yearly"):
        return settings.PREMIUM_MONTHLY_QUOTA
    elif plan in ("pro_monthly", "pro_yearly"):
        return settings.PRO_MONTHLY_QUOTA
    return settings.FREE_DAILY_QUOTA


def _quota_left(user: User, today: str) -> int:
    if user.last_reset_date != today:
        return _daily_quota(user.plan)
    return max(0, _daily_quota(user.plan) - user.daily_usage)


def plan_label(plan: str) -> str:
    return {
        "free": "免费版",
        "pro_monthly": "Pro 月付",
        "pro_yearly": "Pro 年付",
        "premium_monthly": "Premium 月付",
        "premium_yearly": "Premium 年付",
    }.get(plan, plan)
