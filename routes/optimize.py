"""
简历优化路由 — 核心业务
"""
import datetime
import json
import re
import io
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from openai import OpenAI

from models.database import get_db
from models.models import User, History
from routes.auth import user_info, _quota_left, _daily_quota
from utils.security import decode_access_token
from utils.scoring import score_resume_multidimensional
from utils.export import build_docx
from config import settings

router = APIRouter(prefix="/api", tags=["优化"])

# DeepSeek 客户端
client = OpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)

SYSTEM_PROMPT = """你是资深HR总监和简历优化专家，拥有15年中英文简历审阅经验。

## 你的任务
分析用户的简历和目标职位描述(JD)，输出一份结构化的JSON结果。

## 分析维度
1. match_score: 匹配度评分 (0-100整数)
2. strengths: 简历中与JD高度匹配的3-5个亮点列表
3. gaps: 简历中缺失但JD要求的3-5个核心技能/经验列表
4. optimized_resume: 完整改写版简历
5. suggestions: 逐条修改建议

## 优化原则
- 使用STAR法则(Situation-Task-Action-Result)改写项目经验
- 数据定量化: "QPS从200提升至1200，提升500%" 优于 "大大提升了性能"
- 融入JD中的关键词和行业术语
- 去除与目标职位无关的内容
- 保持专业、简洁、有力的语言风格
- 中文简历用中文，英文JD关键词保留英文

## 输出格式（严格遵守JSON）
{
  "match_score": 整数0-100,
  "strengths": ["优势1", "优势2"],
  "gaps": ["差距1", "差距2"],
  "optimized_resume": {
    "name": "姓名",
    "summary": "个人总结(2-3句，突出与JD的匹配度)",
    "skills": ["技能1", "技能2"],
    "experience": [
      {
        "company": "公司名",
        "title": "职位",
        "duration": "起止时间",
        "bullets": ["STAR法改写后的要点1", "要点2"]
      }
    ],
    "education": [{"school": "学校", "degree": "学位", "year": "年份"}],
    "other": ["证书/语言/其他"]
  },
  "suggestions": [
    {"section": "模块名", "issue": "问题", "suggestion": "具体改法", "example": "示例改写文本"}
  ]
}"""


# ── 辅助 ──
def _parse_file(content: bytes, filename: str) -> str:
    f = filename.lower()
    if f.endswith(".pdf"):
        from PyPDF2 import PdfReader
        reader = PdfReader(io.BytesIO(content))
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    elif f.endswith(".docx"):
        from docx import Document
        doc = Document(io.BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    else:
        for enc in ["utf-8", "gbk", "gb2312", "latin-1"]:
            try:
                return content.decode(enc)
            except UnicodeDecodeError:
                continue
        return content.decode("utf-8", errors="replace")


async def _get_user_from_header(request: Request, db: AsyncSession) -> User | None:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:]
    payload = decode_access_token(token)
    if not payload:
        return None
    result = await db.execute(select(User).where(User.id == int(payload["sub"])))
    return result.scalar_one_or_none()


async def _reset_daily(db: AsyncSession, user: User):
    today = datetime.date.today().isoformat()
    if user.last_reset_date != today:
        user.last_reset_date = today
        user.daily_usage = 0
        await db.commit()


# ── 公开路由：无需登录优化 ──
@router.post("/optimize")
async def optimize_public(
    resume: UploadFile = File(None),
    resume_text: str = Form(""),
    job_description: str = Form(""),
):
    """无需登录的简历优化"""
    if resume and resume.filename:
        content = await resume.read()
        raw = _parse_file(content, resume.filename)
    elif resume_text.strip():
        raw = resume_text.strip()
    else:
        raise HTTPException(400, "请上传简历或粘贴文本")

    jd = job_description.strip()
    if not jd:
        raise HTTPException(400, "请输入职位描述")

    return await _do_optimize(raw, jd)


# ── 会员路由：登录后优化（记录历史） ──
@router.post("/optimize-pro")
async def optimize_pro(
    request: Request,
    resume: UploadFile = File(None),
    resume_text: str = Form(""),
    job_description: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    """需要登录（消耗配额）"""
    user = await _get_user_from_header(request, db)
    if not user:
        raise HTTPException(401, "请先登录")

    # 重置每日额度
    await _reset_daily(db, user)

    # 检查配额
    quota_left = _quota_left(user, datetime.date.today().isoformat())
    if quota_left <= 0:
        raise HTTPException(429, f"今日免费额度已用完，请升级 Pro。当前: {_daily_quota(user.plan)}次/天")

    # 解析
    if resume and resume.filename:
        content = await resume.read()
        raw = _parse_file(content, resume.filename)
    elif resume_text.strip():
        raw = resume_text.strip()
    else:
        raise HTTPException(400, "请上传简历或粘贴文本")

    jd = job_description.strip()
    if not jd:
        raise HTTPException(400, "请输入职位描述")

    # 执行优化
    result = await _do_optimize(raw, jd)

    # 扣配额
    user.daily_usage += 1
    user.total_usage += 1

    # 记录历史
    history = History(
        user_id=user.id,
        resume_text=raw[:500],
        jd_text=jd[:500],
        match_score=result["data"]["match_score"],
        result_json=json.dumps(result["data"], ensure_ascii=False),
        input_tokens=result["meta"]["input_tokens"],
        output_tokens=result["meta"]["output_tokens"],
        cost_yuan=int(result["meta"]["cost_yuan"] * 10000),  # 存分为单位
    )
    db.add(history)
    await db.commit()

    # 附加用户信息
    result["user"] = user_info(user)
    result["user"]["quota_left"] = quota_left - 1
    return result


# ── 多维打分 ──
@router.post("/score")
async def score_extra(
    resume_text: str = Form(""),
    job_description: str = Form(""),
    ai_match_score: int = Form(0),
):
    """对简历进行多维度评分"""
    return score_resume_multidimensional(resume_text, job_description, ai_match_score)


# ── 导出 Word ──
@router.post("/export-docx")
async def export_docx(result_data: str = Form("")):
    """导出优化结果为 Word 文件"""
    try:
        data = json.loads(result_data)
    except json.JSONDecodeError:
        raise HTTPException(400, "数据格式错误")

    buf = build_docx(data)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=优化后的简历.docx"},
    )


# ── 历史记录 ──
@router.get("/history")
async def list_history(request: Request, db: AsyncSession = Depends(get_db)):
    user = await _get_user_from_header(request, db)
    if not user:
        raise HTTPException(401, "请先登录")

    result = await db.execute(
        select(History).where(History.user_id == user.id).order_by(History.created_at.desc()).limit(20)
    )
    records = result.scalars().all()
    return [{
        "id": r.id,
        "match_score": r.match_score,
        "resume_snippet": r.resume_text[:100],
        "jd_snippet": r.jd_text[:100],
        "input_tokens": r.input_tokens,
        "output_tokens": r.output_tokens,
        "cost_yuan": r.cost_yuan / 10000,
        "created_at": r.created_at.isoformat(),
        "result": json.loads(r.result_json) if r.result_json else None,
    } for r in records]


# ── 核心：调用 DeepSeek ──
async def _do_optimize(raw: str, jd: str):
    try:
        response = client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"## 我的简历\n{raw}\n\n## 目标职位描述\n{jd}"},
            ],
            temperature=0.3,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        raise HTTPException(500, f"AI 服务异常: {str(e)}")

    ai_output = response.choices[0].message.content
    try:
        result_data = json.loads(ai_output)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", ai_output)
        if match:
            result_data = json.loads(match.group())
        else:
            raise HTTPException(500, "AI 返回格式异常，请重试")

    usage = response.usage
    cost_input = (usage.prompt_tokens / 1_000_000) * 1
    cost_output = (usage.completion_tokens / 1_000_000) * 2
    total_cost = round(cost_input + cost_output, 6)

    # 多维打分
    scores = score_resume_multidimensional(raw, jd, result_data.get("match_score", 0))

    return {
        "success": True,
        "data": result_data,
        "scores": scores,
        "meta": {
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "cost_yuan": total_cost,
            "model": settings.DEEPSEEK_MODEL,
        },
    }
