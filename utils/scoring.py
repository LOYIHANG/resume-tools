"""
简历打分系统 — 多维度 HR 评分
"""
import re
import math


def score_resume_multidimensional(resume_text: str, jd_text: str, ai_match_score: int) -> dict:
    """
    从 6 个维度评估简历质量，返回 0-100 分。
    维度：关键词匹配 / 量化成果 / 结构完整性 / 内容长度 / 动词密度 / AI匹配度
    """

    # 1. 关键词匹配度 (25分)
    jd_keywords = extract_keywords(jd_text)
    resume_lower = resume_text.lower()
    keyword_hits = sum(1 for kw in jd_keywords if kw.lower() in resume_lower)
    keyword_score = min(25, int(keyword_hits / max(1, len(jd_keywords)) * 25))

    # 2. 量化成果 (20分) — 是否有数字/百分比
    numbers = len(re.findall(r"\d+", resume_text))
    percentages = len(re.findall(r"\d+%", resume_text))
    quant_score = min(20, numbers + percentages * 2)

    # 3. 结构完整性 (15分) — 是否包含关键模块
    sections = ["工作经历", "经验", "项目", "教育", "技能", "证书", "自我评价", "联系方式"]
    section_hits = sum(1 for s in sections if s.lower() in resume_lower)
    structure_score = min(15, section_hits * 2)

    # 4. 内容长度 (10分) — 太短含金量低，太长冗杂
    length = len(resume_text)
    if length < 200:
        length_score = 3
    elif length < 500:
        length_score = 6
    elif length < 1500:
        length_score = 10
    elif length < 3000:
        length_score = 8
    else:
        length_score = 5

    # 5. 动词密度 (10分) — 使用行动动词而非被动描述
    action_verbs = ["负责", "主导", "完成", "实现", "优化", "建立", "管理", "设计", "开发",
                    "提升", "减少", "增加", "领导", "推动", "创建", "交付", "达成"]
    verb_hits = sum(1 for v in action_verbs if v in resume_text)
    verb_score = min(10, verb_hits)

    # 6. AI 匹配度 (20分) — 使用 AI 返回的分数折算
    ai_score = max(0, min(20, int(ai_match_score * 0.2)))

    total = keyword_score + quant_score + structure_score + length_score + verb_score + ai_score

    return {
        "total": min(100, total),
        "breakdown": {
            "keyword_match": {"score": keyword_score, "max": 25, "label": "关键词匹配"},
            "quantitative": {"score": quant_score, "max": 20, "label": "量化成果"},
            "structure": {"score": structure_score, "max": 15, "label": "结构完整性"},
            "length": {"score": length_score, "max": 10, "label": "内容精炼度"},
            "action_verbs": {"score": verb_score, "max": 10, "label": "行动力表达"},
            "ai_match": {"score": ai_score, "max": 20, "label": "AI 匹配度"},
        },
        "level": _score_to_level(total),
    }


def extract_keywords(text: str) -> list[str]:
    """从 JD 中提取关键词"""
    # 技术栈关键词
    tech_patterns = [
        r"Python|Java|JavaScript|TypeScript|Go|Rust|C\+\+|Ruby|PHP|Swift|Kotlin|Scala|Shell",
        r"React|Vue|Angular|Node\.js|Django|Flask|Spring|Express|FastAPI|Next\.js|Nuxt",
        r"MySQL|PostgreSQL|MongoDB|Redis|Elasticsearch|Kafka|RabbitMQ|Docker|Kubernetes|AWS|Azure|GCP|Jenkins|Git",
        r"TensorFlow|PyTorch|Scikit-learn|Pandas|NumPy|Hadoop|Spark|Flink|Hive",
        r"微服务|分布式|高并发|高可用|敏捷|DevOps|CI/CD|DDD|TDD",
    ]
    keywords = []
    for pat in tech_patterns:
        keywords.extend(re.findall(pat, text))

    # 能力关键词
    skill_words = []
    for word in ["管理", "领导", "沟通", "分析", "设计", "架构", "优化", "性能",
                  "团队", "框架", "系统", "平台", "方案", "策略", "数据", "用户",
                  "产品", "项目", "质量", "安全", "运维", "测试", "开发", "算法"]:
        if word in text:
            skill_words.append(word)
    keywords.extend(skill_words)

    # 年限要求
    year_match = re.findall(r"(\d+)\s*年", text)
    if year_match:
        keywords.append(f"{year_match[0]}年经验")

    return list(set(keywords))[:20]


def _score_to_level(score: int) -> dict:
    if score >= 90:
        return {"level": "S", "name": "顶级简历", "color": "#7c3aed",
                "desc": "JD高度匹配，量化成果丰富，结构完整"}
    elif score >= 80:
        return {"level": "A", "name": "优秀简历", "color": "#059669",
                "desc": "匹配良好，部分细节可优化"}
    elif score >= 65:
        return {"level": "B", "name": "良好简历", "color": "#2563eb",
                "desc": "基本合格，需针对性改进"}
    elif score >= 50:
        return {"level": "C", "name": "需改进", "color": "#d97706",
                "desc": "存在明显短板，建议大幅优化"}
    else:
        return {"level": "D", "name": "需要重写", "color": "#dc2626",
                "desc": "简历结构和内容需要全面重构"}
