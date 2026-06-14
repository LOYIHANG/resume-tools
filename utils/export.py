"""
简历导出 — 生成真正的 Word (.docx) 和 PDF
"""
import io
from docx import Document
from docx.shared import Pt, Inches, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE


def build_docx(optimized_data: dict) -> io.BytesIO:
    """根据 AI 优化结果生成专业 Word 简历"""
    r = optimized_data.get("optimized_resume", optimized_data)
    doc = Document()

    # 页面设置
    section = doc.sections[0]
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    style = doc.styles["Normal"]
    style.font.name = "微软雅黑"
    style.font.size = Pt(10.5)
    style.paragraph_format.space_after = Pt(2)
    style.paragraph_format.line_spacing = 1.5

    # ── 姓名 ──
    name = r.get("name", "")
    if name:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(name)
        run.bold = True
        run.font.size = Pt(22)

    # ── 个人总结 ──
    summary = r.get("summary", "")
    if summary:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(8)
        # 添加上下边框线
        p_border = doc.add_paragraph()
        p_border.paragraph_format.space_before = Pt(0)
        p_border.paragraph_format.space_after = Pt(0)
        run = p_border.add_run("─" * 60)
        run.font.size = Pt(6)
        run.font.color.rgb = RGBColor(180, 180, 180)

        p2 = doc.add_paragraph()
        run2 = p2.add_run(summary)
        run2.italic = True
        run2.font.size = Pt(10)

        p_border2 = doc.add_paragraph()
        run_b = p_border2.add_run("─" * 60)
        run_b.font.size = Pt(6)
        run_b.font.color.rgb = RGBColor(180, 180, 180)

    # ── 核心技能 ──
    skills = r.get("skills", [])
    if skills:
        add_section_title(doc, "核心技能")
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.5)
        run = p.add_run(" · ".join(skills))
        run.font.size = Pt(10)

    # ── 工作经历 ──
    experience = r.get("experience", [])
    if experience:
        add_section_title(doc, "工作经历")
        for exp in experience:
            # 公司 + 时间
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.space_before = Pt(8)
            run_company = p.add_run(exp.get("company", ""))
            run_company.bold = True
            run_company.font.size = Pt(11)
            duration = exp.get("duration", "")
            if duration:
                run_dur = p.add_run(f"    {duration}")
                run_dur.font.size = Pt(9)
                run_dur.font.color.rgb = RGBColor(128, 128, 128)

            # 职位
            title = exp.get("title", "")
            if title:
                p2 = doc.add_paragraph()
                p2.paragraph_format.left_indent = Cm(0.5)
                run_title = p2.add_run(title)
                run_title.font.size = Pt(10)
                run_title.font.color.rgb = RGBColor(80, 80, 80)

            # 要点
            for bullet in exp.get("bullets", []):
                p3 = doc.add_paragraph()
                p3.paragraph_format.left_indent = Cm(1)
                p3.style.paragraph_format.space_after = Pt(1)
                run_bullet = p3.add_run(f"• {bullet}")
                run_bullet.font.size = Pt(10)

    # ── 教育背景 ──
    education = r.get("education", [])
    if education:
        add_section_title(doc, "教育背景")
        for edu in education:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            school = edu.get("school", "")
            degree = edu.get("degree", "")
            year = edu.get("year", "")
            text = f"{school} — {degree}"
            if year:
                text += f" ({year})"
            run = p.add_run(text)
            run.font.size = Pt(10)

    # ── 其他 ──
    other = r.get("other", [])
    if other:
        add_section_title(doc, "证书/语言/其他")
        for item in other:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            run = p.add_run(f"• {item}")
            run.font.size = Pt(10)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def add_section_title(doc: Document, title: str):
    """添加区块标题"""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = RGBColor(30, 30, 30)
    # 底部加一条线
    p_border = doc.add_paragraph()
    p_border.paragraph_format.space_before = Pt(0)
    p_border.paragraph_format.space_after = Pt(4)
    run_b = p_border.add_run("─" * 60)
    run_b.font.size = Pt(4)
    run_b.font.color.rgb = RGBColor(200, 200, 200)
