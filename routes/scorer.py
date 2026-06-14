"""
简历评分 — 上传简历 → 多维度 HR 评分 + AI 深度点评
"""
import json
import re
import io
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from openai import OpenAI
from PyPDF2 import PdfReader
from docx import Document
from config import settings

router = APIRouter(prefix="/api/scorer", tags=["简历评分"])

client = OpenAI(api_key=settings.DEEPSEEK_API_KEY, base_url=settings.DEEPSEEK_BASE_URL)

SCORER_PROMPT = """你是拥有20年经验的HRVP，阅简历无数。对这份简历进行严格评分。

## 评分维度（总分100）
1. 内容完整度 (20分) - 是否包含所有必要模块
2. 表述专业度 (20分) - 措辞是否正式、动词是否有力
3. 量化成果 (20分) - 是否有数字、百分比、具体成果
4. 结构清晰度 (15分) - 排版、逻辑是否清晰
5. 亮点吸引力 (15分) - 能否在10秒内抓住HR眼球
6. 无冗余度 (10分) - 是否简洁、无废话

## 输出JSON格式
{
  "total_score": 0-100,
  "level": {"grade": "S/A/B/C/D", "label": "评级名称", "color": "十六进制"},
  "dimensions": [
    {"name": "内容完整度", "score": 0, "max": 20, "comment": "点评", "icon": "📋"},
    {"name": "表述专业度", "score": 0, "max": 20, "comment": "点评", "icon": "✍️"},
    {"name": "量化成果", "score": 0, "max": 20, "comment": "点评", "icon": "📊"},
    {"name": "结构清晰度", "score": 0, "max": 15, "comment": "点评", "icon": "🗂️"},
    {"name": "亮点吸引力", "score": 0, "max": 15, "comment": "点评", "icon": "⭐"},
    {"name": "无冗余度", "score": 0, "max": 10, "comment": "点评", "icon": "🎯"}
  ],
  "overall_review": "总体评价 80-150字",
  "top3_strengths": ["最强优势1", "最强优势2", "最强优势3"],
  "top3_weaknesses": ["最大问题1", "最大问题2", "最大问题3"],
  "quick_fixes": ["15分钟能改的修复1", "修复2", "修复3"],
  "ats_analysis": {"score": 0-100, "issues": ["ATS系统问题"], "keyword_suggestions": ["建议补充的关键词"]},
  "industry_benchmark": {"percentile": 0-100, "comment": "在同行业中的水平评价"}
}"""


def _parse_file(content: bytes, filename: str) -> str:
    f = filename.lower()
    if f.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    elif f.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    else:
        for enc in ["utf-8", "gbk", "gb2312", "latin-1"]:
            try:
                return content.decode(enc)
            except UnicodeDecodeError:
                continue
        return content.decode("utf-8", errors="replace")


@router.post("/score")
async def score_resume(
    resume: UploadFile = File(None),
    resume_text: str = Form(""),
    target_industry: str = Form("通用"),
    target_level: str = Form("初中级"),
):
    """上传简历 → 多维度评分 + AI 深度点评"""
    # 解析简历
    if resume and resume.filename:
        content = await resume.read()
        raw = _parse_file(content, resume.filename)
    elif resume_text.strip():
        raw = resume_text.strip()
    else:
        raise HTTPException(400, "请上传简历文件或粘贴简历文本")

    if len(raw) < 50:
        raise HTTPException(400, "简历内容过短（至少50字），请提供完整简历")

    # 第一步：算法快速打分
    quick_score = _quick_score(raw)

    # 第二步：AI 深度评分
    context = f"目标行业: {target_industry}\n目标级别: {target_level}\n\n简历内容:\n{raw}"

    try:
        response = client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SCORER_PROMPT},
                {"role": "user", "content": context},
            ],
            temperature=0.2,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        raise HTTPException(500, f"AI 评分失败: {str(e)}")

    ai_output = response.choices[0].message.content
    try:
        result = json.loads(ai_output)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", ai_output)
        if match:
            result = json.loads(match.group())
        else:
            raise HTTPException(500, "AI 评分返回异常")

    usage = response.usage
    cost = round((usage.prompt_tokens / 1_000_000) * 1 + (usage.completion_tokens / 1_000_000) * 2, 6)

    return JSONResponse({
        "success": True,
        "data": result,
        "quick_score": quick_score,
        "meta": {
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "cost_yuan": cost,
            "industry": target_industry,
            "level": target_level,
        },
    })


def _quick_score(text: str) -> dict:
    """本地快速评估"""
    length = len(text)
    sections = ["教育", "经历", "经验", "项目", "技能", "证书", "荣誉", "自我", "联系", "电话",
                "education", "experience", "skills", "project", "certificate"]
    found = sum(1 for s in sections if s.lower() in text.lower())

    numbers = len(re.findall(r"\d+", text))
    percentages = len(re.findall(r"\d+%", text))
    bullet_count = text.count("•") + text.count("- ") + text.count("* ")

    structure = min(30, found * 3)
    quantitative = min(30, numbers + percentages * 3)
    content_score = min(20, int(length / 50))
    formatting = min(20, bullet_count * 3)

    total = structure + quantitative + content_score + formatting

    return {
        "total": min(100, total),
        "breakdown": {
            "结构检出": min(30, found * 3),
            "量化指标": min(30, numbers + percentages * 3),
            "内容丰富度": min(20, int(length / 50)),
            "排版格式": min(20, bullet_count * 3),
        },
        "text_length": length,
        "sections_found": found,
        "numbers_found": numbers,
        "percentages_found": percentages,
    }
