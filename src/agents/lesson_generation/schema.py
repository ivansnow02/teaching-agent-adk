from typing import List, Literal
from pydantic import BaseModel, Field


class TeachingSection(BaseModel):
    """
    定义章节内的一个最小教学单元（小节）。
    """

    section_title: str = Field(description="小节标题，例如 '1.1 什么是注意力机制'")
    section_type: Literal["theory", "experiment", "case_study", "practice"] = Field(
        description="小节类型：theory(理论讲解), experiment(实训操作), case_study(案例分析), practice(随堂练习)。这决定了后续 Content Writer 采用哪种写作风格。"
    )
    key_points: str = Field(
        description="本小节必须覆盖的关键知识点列表。例如 'QKV矩阵的定义, Softmax的作用'。"
    )


class ChapterPlan(BaseModel):
    """
    这是 'lesson_logic_planner' Agent 的输出产物。
    """

    chapter_title: str = Field(description="本章总标题")
    target_audience: str = Field(
        description="目标受众，例如 '大二计算机专业学生'，用于控制生成内容的深度。"
    )
    learning_goals: str = Field(description="本章的整体教学目标。")
    sections: List[TeachingSection] = Field(
        description="按逻辑顺序排列的教学小节列表。"
    )


class SingleSectionResult(BaseModel):
    section_title: str = Field(description="当前小节标题")
    content_markdown: str = Field(description="当前小节的详细正文内容(Markdown)")
    cited_references: str = Field(description="本节引用的来源")


class SectionContent(BaseModel):
    """
    对应单个 TeachingSection 的生成内容。
    """

    section_title: str = Field(description="对应大纲中的小节标题")
    content_markdown: str = Field(
        description="生成的详细正文内容，使用 Markdown 格式。包含定义、公式(LaTeX)、代码块等。"
    )
    cited_references: str = Field(description="本节内容引用了知识库中的哪些源文档。")


class DraftChapter(BaseModel):
    """
    这是 'content_writer' Agent 的输出，也是 Evaluator 审查的对象。
    """

    chapter_title: str = Field(description="章节标题")
    sections_content: List[SectionContent] = Field(description="所有小节的内容列表")


class PedagogicalFeedback(BaseModel):
    """
    对应 Deep Research 的 Feedback 模型。
    由 'pedagogical_evaluator' (质检员) 生成，用于决定是否需要返工。
    """

    grade: Literal["pass", "fail"] = Field(
        description="评估结果。'pass' 表示教案质量合格，可输出；'fail' 表示存在严重缺陷（幻觉、遗漏、晦涩），需要修正。"
    )

    critique: str = Field(
        description="详细的评审意见。指出哪一节讲错了、哪一节逻辑不通或缺少案例。"
    )
