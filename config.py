"""
全局配置 — 集中管理所有参数
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # DeepSeek API
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "你的key")
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "resume-optimizer-secret-change-in-production")
    ACCESS_TOKEN_EXPIRE_DAYS: int = 30

    # 数据库（生产环境用 Railway 挂载卷，本地用当前目录）
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./resume_optimizer.db")
    # 应用端口
    PORT: int = int(os.getenv("PORT", "8000"))

    # 免费额度
    FREE_DAILY_QUOTA: int = 2
    PRO_MONTHLY_QUOTA: int = 100
    PREMIUM_MONTHLY_QUOTA: int = 999

    # 支付（微信/支付宝 配置 — 需要商户号，此处用占位）
    WECHAT_APP_ID: str = os.getenv("WECHAT_APP_ID", "")
    WECHAT_MCH_ID: str = os.getenv("WECHAT_MCH_ID", "")
    WECHAT_API_KEY: str = os.getenv("WECHAT_API_KEY", "")
    ALIPAY_APP_ID: str = os.getenv("ALIPAY_APP_ID", "")

    # 定价（分）
    PRICE_PRO_MONTHLY: int = 2900  # ¥29
    PRICE_PRO_YEARLY: int = 27800  # ¥278
    PRICE_PREMIUM_MONTHLY: int = 6900  # ¥69
    PRICE_PREMIUM_YEARLY: int = 66200  # ¥662

    # 应用
    APP_NAME: str = "简历优化神器"
    APP_VERSION: str = "3.0"


settings = Settings()
