"""
业务模型 — User / Order / History / Quota
"""
import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum as SAEnum
from sqlalchemy.orm import relationship
from models.database import Base
import enum


class PlanType(str, enum.Enum):
    free = "free"
    pro_monthly = "pro_monthly"
    pro_yearly = "pro_yearly"
    premium_monthly = "premium_monthly"
    premium_yearly = "premium_yearly"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    plan = Column(String(50), default=PlanType.free.value)
    plan_expires_at = Column(DateTime, nullable=True)
    daily_usage = Column(Integer, default=0)
    last_reset_date = Column(String(10), default="")
    total_usage = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    is_active = Column(Boolean, default=True)

    orders = relationship("Order", back_populates="user")
    histories = relationship("History", back_populates="user")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    plan = Column(String(50), nullable=False)
    amount_yuan = Column(Integer, default=0)  # 单位：分
    order_no = Column(String(50), unique=True, index=True)
    payment_method = Column(String(20), default="")  # wechat / alipay / manual
    paid = Column(Boolean, default=False)
    paid_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", back_populates="orders")


class History(Base):
    __tablename__ = "histories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    resume_text = Column(Text, default="")
    jd_text = Column(Text, default="")
    match_score = Column(Integer, default=0)
    result_json = Column(Text, default="")  # JSON 串
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    cost_yuan = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", back_populates="histories")
