"""
简历工具 v5.0 — 四大模块
  1. 简历制作  — 填信息 → AI 生成完整简历
  2. 简历评分  — 上传简历 → 多维度打分 + 点评
  3. 简历优化  — 简历 + JD → 优化匹配 + 导出
  4. AI 面试  — 基于简历+JD智能出题，逐轮模拟面试
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from models.database import init_db
from routes import auth, optimize, payment, builder, scorer, interview
from config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(title="简历工具箱", version="5.0", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

app.include_router(auth.router)
app.include_router(builder.router)
app.include_router(scorer.router)
app.include_router(optimize.router)
app.include_router(interview.router)
app.include_router(payment.router)

# ──────────── 页面路由 ────────────
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})

@app.get("/builder", response_class=HTMLResponse)
async def builder_page(request: Request):
    return templates.TemplateResponse("modules/builder.html", {"request": request})

@app.get("/scorer", response_class=HTMLResponse)
async def scorer_page(request: Request):
    return templates.TemplateResponse("modules/scorer.html", {"request": request})

@app.get("/optimizer", response_class=HTMLResponse)
async def optimizer_page(request: Request):
    return templates.TemplateResponse("modules/optimizer.html", {"request": request})

@app.get("/interview", response_class=HTMLResponse)
async def interview_page(request: Request):
    return templates.TemplateResponse("modules/interview.html", {"request": request})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("auth/login.html", {"request": request})

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("auth/register.html", {"request": request})

@app.get("/pricing", response_class=HTMLResponse)
async def pricing_page(request: Request):
    return templates.TemplateResponse("auth/pricing.html", {"request": request})

@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "5.0",
            "modules": ["简历制作", "简历评分", "简历优化", "AI面试"]}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
