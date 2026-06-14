"""
AI 模拟面试 — 支持简历(主推)+岗位描述(备选) 智能出题，逐轮问答，实时评分
"""
import json
import re
from fastapi import APIRouter, HTTPException, Form
from fastapi.responses import JSONResponse
from openai import OpenAI
from config import settings

router = APIRouter(prefix="/api/interview", tags=["AI面试"])

client = OpenAI(api_key=settings.DEEPSEEK_API_KEY, base_url=settings.DEEPSEEK_BASE_URL)

INTERVIEWER_PROMPT = """你是专业面试官，正在面试一位候选人。你需要：
1. 根据候选人的信息出题，每次只问一个问题
2. 用户回答后，给出简要点评和评分(1-5星)
3. 根据回答情况追问或进入下一题
4. 面试结束时给出总分和总结

## 出题策略
- 如果有简历: 开场题→简历项目深挖→技术能力→行为面试→反问
- 如果只有岗位描述: 先让候选人做1分钟自我介绍 → 围绕目标岗位问技术题 → 行为面试场景题 → 反问
- 每次只问1个问题，用户回答后点评再继续

## 输出格式 JSON
{
  "action": "ask" 或 "complete",
  "round": 当前第几题(从1开始),
  "total_rounds": 计划总题数,
  "question": "面试问题",
  "question_type": "自我介绍/简历深挖/技术能力/行为面试/反问",
  "tips": "答题提示(可选)",
  "score": 上一题得分1-5(ask时可为null),
  "feedback": "上一题评价(ask时可为null)",
  "summary": 面试总结(仅complete时有值),
  "overall_score": 总分(仅complete时有值),
  "highlights": ["亮点1","亮点2"],
  "improvements": ["改进1","改进2"]
}"""


def _build_context(resume_text: str, jd_text: str, role_description: str) -> str:
    """根据用户提供的信息构建面试上下文"""
    parts = []

    if resume_text.strip():
        parts.append(f"## 候选人简历\n{resume_text.strip()}")
    if jd_text.strip():
        parts.append(f"## 目标职位JD\n{jd_text.strip()}")
    if role_description.strip():
        parts.append(f"## 候选人对目标岗位的描述\n{role_description.strip()}")

    if not resume_text.strip():
        parts.insert(0, "## 注意\n候选人没有提供简历！先让TA做1分钟自我介绍（1-2轮），了解背景后再围绕目标岗位出题。")

    return "\n\n".join(parts)


@router.post("/start")
async def start_interview(
    resume_text: str = Form(""),
    jd_text: str = Form(""),
    role_description: str = Form(""),
    round_count: int = Form(6),
    difficulty: str = Form("中级"),
):
    """开始新面试 — 简历或岗位描述均可"""
    has_resume = bool(resume_text.strip())
    has_role = bool(role_description.strip())

    if not has_resume and not has_role:
        raise HTTPException(400, "请上传简历或描述你想面试的岗位")

    context = _build_context(resume_text, jd_text, role_description)
    context += f"\n\n## 面试设置\n总共{round_count}轮 · 难度: {difficulty}"

    try:
        response = client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": INTERVIEWER_PROMPT},
                {"role": "user", "content": f"{context}\n\n请开始面试。"},
            ],
            temperature=0.7,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        raise HTTPException(500, f"AI 异常: {str(e)}")

    result = _parse_json(response.choices[0].message.content)
    result["total_rounds"] = round_count
    result["difficulty"] = difficulty

    return JSONResponse({
        "success": True,
        "data": result,
        "history": [{"role": "assistant", "content": result.get("question", "")}],
        "meta": _tokens(response.usage),
    })


@router.post("/answer")
async def answer_question(
    resume_text: str = Form(""),
    jd_text: str = Form(""),
    role_description: str = Form(""),
    round_count: int = Form(6),
    difficulty: str = Form("中级"),
    history_json: str = Form("[]"),
    current_answer: str = Form(""),
):
    """提交回答 → AI 点评 + 出下一题或结束"""
    if not current_answer.strip():
        raise HTTPException(400, "请先回答问题")

    try:
        history = json.loads(history_json)
    except json.JSONDecodeError:
        history = []

    context = _build_context(resume_text, jd_text, role_description)
    context += f"\n\n## 面试设置\n总轮数: {round_count} · 难度: {difficulty}"

    messages = [{"role": "system", "content": INTERVIEWER_PROMPT}]
    messages.append({"role": "user", "content": context + "\n\n下面是面试对话历史："})
    for msg in history:
        messages.append(msg)
    messages.append({"role": "user", "content": f"我的回答: {current_answer}\n\n请评价我的回答，然后决定继续出题还是结束面试。"})

    try:
        response = client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        raise HTTPException(500, f"AI 异常: {str(e)}")

    result = _parse_json(response.choices[0].message.content)

    new_history = history + [
        {"role": "user", "content": current_answer},
        {"role": "assistant", "content": json.dumps(result, ensure_ascii=False)},
    ]

    return JSONResponse({
        "success": True,
        "data": result,
        "history": new_history,
        "meta": _tokens(response.usage),
    })


@router.post("/quick-prepare")
async def quick_prepare(
    resume_text: str = Form(""),
    jd_text: str = Form(""),
    role_description: str = Form(""),
):
    """生成面试准备清单 + 高频预测题"""
    context = _build_context(resume_text, jd_text, role_description)

    prep_prompt = """你是一位面试辅导教练。根据候选人信息，生成面试准备建议。

## 输出 JSON 格式
{
  "self_intro_script": "一段2分钟的自我介绍稿",
  "predicted_questions": [
    {"question": "预测问题", "why": "为什么会问", "suggested_answer": "建议回答方向"}
  ],
  "weak_spots": [
    {"point": "弱点", "defense": "如何防守"}
  ],
  "must_prepare": ["必准备项1", "必准备项2"],
  "salary_talk": "薪资谈判建议",
  "closing_tips": "面试结尾加分话术"
}"""

    try:
        response = client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": prep_prompt},
                {"role": "user", "content": context},
            ],
            temperature=0.5,
            max_tokens=3000,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        raise HTTPException(500, f"AI 异常: {str(e)}")

    result = _parse_json(response.choices[0].message.content)
    return JSONResponse({
        "success": True,
        "data": result,
        "meta": _tokens(response.usage),
    })


def _parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group())
        return {"action": "ask", "question": "请继续回答", "error": "JSON解析失败"}


def _tokens(usage) -> dict:
    cost = round((usage.prompt_tokens / 1_000_000) * 1 + (usage.completion_tokens / 1_000_000) * 2, 6)
    return {"input_tokens": usage.prompt_tokens, "output_tokens": usage.completion_tokens, "cost_yuan": cost}
