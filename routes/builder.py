"""
简历制作 — 用户填写信息 → AI 生成完整简历
"""
import json
import re
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from openai import OpenAI
from config import settings

router = APIRouter(prefix="/api/builder", tags=["简历制作"])

client = OpenAI(api_key=settings.DEEPSEEK_API_KEY, base_url=settings.DEEPSEEK_BASE_URL)

BUILDER_PROMPT = """你是资深简历写作专家，擅长帮求职者快速生成专业、有说服力的中英文简历。

## 任务
根据用户提供的信息，生成一份结构完整、措辞专业的简历。

## 要求
1. 从用户信息中提取最有价值的内容，用STAR法则改写经历
2. 数据量化：把"做了很多项目"写成"主导8个跨部门项目，交付准时率100%"
3. 行动动词优先：用"主导/设计/优化/实现/推动"替代"负责/参与"
4. 格式统一、排版专业
5. 如果用户没填某个字段，用合理推断补全或留空
6. 个人总结部分要突出核心竞争力

## 严格JSON输出格式
{
  "name": "姓名（必填）",
  "photo_placeholder": "照片位置提示",
  "contact": {
    "phone": "手机号",
    "email": "邮箱",
    "linkedin": "LinkedIn链接（没有则空）",
    "github": "GitHub链接（没有则空）"
  },
  "summary": "个人总结 2-3句话，概括核心竞争力和职业目标",
  "skills": {
    "technical": ["技术技能"],
    "soft": ["软技能"],
    "languages": ["语言能力"],
    "certificates": ["证书资质"]
  },
  "experience": [
    {
      "company": "公司名",
      "title": "职位",
      "duration": "2022.06 - 至今",
      "bullets": ["STAR法则改写的要点", "每个要点含数字或具体成果"]
    }
  ],
  "education": [
    {"school": "学校", "degree": "学位·专业", "year": "年份", "gpa": "GPA（可选）", "honors": "在校荣誉"}
  ],
  "projects": [
    {"name": "项目名", "description": "一句话描述", "tech": ["所用技术"], "highlights": ["亮点"]}
  ],
  "honors": ["获奖与荣誉"],
  "sections_order": ["summary", "skills", "experience", "projects", "education", "honors"],
  "formatting_notes": ["排版建议"]
}"""


@router.post("/generate")
async def generate_resume(
    name: str = Form(""),
    phone: str = Form(""),
    email: str = Form(""),
    linkedin: str = Form(""),
    github: str = Form(""),
    # 实习/工作经历
    experience_text: str = Form(""),
    # 技能
    skills_text: str = Form(""),
    # 教育
    education_text: str = Form(""),
    # 荣誉/奖项
    honors_text: str = Form(""),
    # 项目经历
    projects_text: str = Form(""),
    # 个人简介/目标
    self_intro: str = Form(""),
    # 目标行业/职位
    target_role: str = Form(""),
    # 其他
    extra: str = Form(""),
    # 风格偏好
    style: str = Form("专业简洁"),
    language: str = Form("zh"),
):
    """根据用户输入生成完整简历"""

    if not name.strip():
        raise HTTPException(400, "请至少填写姓名")

    # 组装用户信息
    user_info_parts = []

    user_info_parts.append(f"## 基本信息\n姓名: {name}\n手机: {phone}\n邮箱: {email}")
    if linkedin:
        user_info_parts.append(f"LinkedIn: {linkedin}")
    if github:
        user_info_parts.append(f"GitHub: {github}")

    if self_intro.strip():
        user_info_parts.append(f"## 个人简介\n{self_intro}")

    if target_role.strip():
        user_info_parts.append(f"## 目标岗位\n{target_role}")

    if experience_text.strip():
        user_info_parts.append(f"## 实习/工作经历\n{experience_text}")

    if skills_text.strip():
        user_info_parts.append(f"## 技能\n{skills_text}")

    if education_text.strip():
        user_info_parts.append(f"## 教育背景\n{education_text}")

    if projects_text.strip():
        user_info_parts.append(f"## 项目经历\n{projects_text}")

    if honors_text.strip():
        user_info_parts.append(f"## 获奖荣誉\n{honors_text}")

    if extra.strip():
        user_info_parts.append(f"## 补充信息\n{extra}")

    prompt = "\n\n".join(user_info_parts)
    style_note = f"\n\n## 风格要求\n{style}\n语言: {'中文' if language == 'zh' else 'English'}"

    try:
        response = client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": BUILDER_PROMPT},
                {"role": "user", "content": prompt + style_note},
            ],
            temperature=0.5,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        raise HTTPException(500, f"AI 生成失败: {str(e)}")

    ai_output = response.choices[0].message.content
    try:
        result = json.loads(ai_output)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", ai_output)
        if match:
            result = json.loads(match.group())
        else:
            raise HTTPException(500, "AI 返回格式异常，请重试")

    usage = response.usage
    cost = round((usage.prompt_tokens / 1_000_000) * 1 + (usage.completion_tokens / 1_000_000) * 2, 6)

    return JSONResponse({
        "success": True,
        "data": result,
        "meta": {
            "input_tokens": usage.prompt_tokens,
            "output_tokens": usage.completion_tokens,
            "cost_yuan": cost,
        },
    })
