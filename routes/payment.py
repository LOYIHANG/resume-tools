"""
支付系统 — 订单创建 / 支付回调 / 模拟支付
"""
import datetime
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.database import get_db
from models.models import User, Order, PlanType
from routes.auth import user_info
from utils.security import decode_access_token
from config import settings

router = APIRouter(prefix="/api/payment", tags=["支付"])

PRICE_MAP = {
    PlanType.pro_monthly.value: settings.PRICE_PRO_MONTHLY,
    PlanType.pro_yearly.value: settings.PRICE_PRO_YEARLY,
    PlanType.premium_monthly.value: settings.PRICE_PREMIUM_MONTHLY,
    PlanType.premium_yearly.value: settings.PRICE_PREMIUM_YEARLY,
}


async def _get_user(request: Request, db: AsyncSession) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "请先登录")
    payload = decode_access_token(auth[7:])
    if not payload:
        raise HTTPException(401, "登录已过期")
    result = await db.execute(select(User).where(User.id == int(payload["sub"])))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(401, "用户不存在")
    return user


# ── 价格列表 ──
@router.get("/plans")
async def list_plans():
    return [
        {"key": "free", "name": "免费版", "price_yuan": 0, "daily_quota": 2,
         "features": ["AI简历优化 ×2/天", "基础匹配度评分", "Word导出"]},
        {"key": "pro_monthly", "name": "Pro 月付", "price_yuan": 29, "period": "月",
         "daily_quota": 100,
         "features": ["AI简历优化 ×100/天", "多维深度打分", "Word/PDF导出",
                       "优化历史记录", "JD关键词分析", "无广告"]},
        {"key": "pro_yearly", "name": "Pro 年付", "price_yuan": 278, "period": "年",
         "daily_quota": 100, "saving": "8折",
         "features": ["同Pro月付所有功能", "年付省¥70", "优先客服支持"]},
        {"key": "premium_monthly", "name": "Premium 月付", "price_yuan": 69, "period": "月",
         "daily_quota": 9999,
         "features": ["无限次数AI优化", "全维度深度分析", "批量简历优化",
                       "HR视角点评", "行业薪资分析", "优先新功能体验"]},
        {"key": "premium_yearly", "name": "Premium 年付", "price_yuan": 662, "period": "年",
         "daily_quota": 9999, "saving": "8折",
         "features": ["同Premium月付所有功能", "年付省¥166", "专属客服"]},
    ]


# ── 创建订单 ──
@router.post("/create-order")
async def create_order(request: Request, plan: str = "", db: AsyncSession = Depends(get_db)):
    user = await _get_user(request, db)

    if plan not in PRICE_MAP:
        raise HTTPException(400, "无效的套餐")

    amount = PRICE_MAP[plan]
    order_no = datetime.datetime.now().strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:8]

    order = Order(
        user_id=user.id,
        plan=plan,
        amount_yuan=amount,
        order_no=order_no,
        payment_method="manual",  # 初始状态
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)

    return {
        "order_no": order.order_no,
        "plan": plan,
        "amount_yuan": amount / 100,
        "created_at": order.created_at.isoformat(),
        "payment_url": f"/api/payment/mock-pay?order_no={order_no}",
        "qr_placeholder": f"weixin://wxpay/bizpayurl?pr={order_no}",  # 真实支付时才有效
    }


# ── 模拟支付（真实环境对接微信/支付宝回调） ──
@router.post("/mock-pay")
async def mock_pay(order_no: str = "", db: AsyncSession = Depends(get_db)):
    """模拟支付 — 生产环境改为微信/支付宝回调验证"""
    result = await db.execute(select(Order).where(Order.order_no == order_no))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "订单不存在")
    if order.paid:
        raise HTTPException(400, "订单已支付")

    # 标记已支付
    order.paid = True
    order.paid_at = datetime.datetime.utcnow()

    # 升级用户套餐
    user_result = await db.execute(select(User).where(User.id == order.user_id))
    user = user_result.scalar_one_or_none()
    if user:
        now = datetime.datetime.utcnow()
        if "yearly" in order.plan:
            expires = now + datetime.timedelta(days=365)
        else:
            expires = now + datetime.timedelta(days=30)

        user.plan = order.plan
        user.plan_expires_at = expires
        # 重置当天额度到新套餐
        user.last_reset_date = ""
        user.daily_usage = 0

    await db.commit()
    return {
        "success": True,
        "message": "支付成功！套餐已激活",
        "plan": order.plan,
        "expires_at": (user.plan_expires_at.isoformat() if user and user.plan_expires_at else None),
    }


# ── 微信支付回调端点（真实对接时使用） ──
@router.post("/wechat-callback")
async def wechat_callback(request: Request, db: AsyncSession = Depends(get_db)):
    """微信支付异步通知 — 需要验证签名"""
    body = await request.body()
    # 生产环境：验证微信签名，解密订单号
    # 这里保留结构，实际对接时填写
    # 参见: https://pay.weixin.qq.com/wiki/doc/apiv3/
    return {"code": "SUCCESS", "message": "ok"}


# ── 支付宝回调端点 ──
@router.post("/alipay-callback")
async def alipay_callback(request: Request, db: AsyncSession = Depends(get_db)):
    """支付宝异步通知 — 需要验证签名"""
    body = await request.body()
    # 生产环境：验证支付宝签名
    return "success"


# ── 查询支付状态 ──
@router.get("/order-status")
async def order_status(order_no: str = "", db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Order).where(Order.order_no == order_no))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "订单不存在")
    return {
        "order_no": order.order_no,
        "plan": order.plan,
        "amount_yuan": order.amount_yuan / 100,
        "paid": order.paid,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "created_at": order.created_at.isoformat(),
    }
