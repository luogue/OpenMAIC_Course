#!/usr/bin/env python3
"""
OpenMAIC LangGraph 工作流编排

工作流结构:
文档解析 → 课程规划 → (并行) 内容生成 × N → (并行) 测验生成 × N → 汇总
"""

try:
    from langgraph.graph import StateGraph, END
    from langgraph.prebuilt import ToolNode
    from typing import TypedDict, List, Dict, Any, Optional
except ImportError:
    raise ImportError("请安装 langgraph: pip install langgraph")

from agents import (
    DocumentParserAgent,
    CoursePlannerAgent,
    ContentGeneratorAgent,
    QuizGeneratorAgent,
    SummaryAgent,
    DocumentChunk,
    CourseOutlineNode,
    QuizQuestion
)

# ========== 状态定义 ==========
class CourseState(TypedDict):
    """工作流状态 - 在智能体之间传递的数据"""
    # 输入
    topic: str
    target_level: str
    pdf_path: Optional[str]
    
    # 中间结果
    document_chunks: List[DocumentChunk]
    outline: List[CourseOutlineNode]
    generated_contents: Dict[str, str]  # node_id -> content
    generated_quizzes: Dict[str, List[QuizQuestion]]  # node_id -> quiz
    
    # 最终结果
    final_course: Optional[Dict[str, Any]]
    
    # 控制流
    current_step: str
    nodes_to_process: List[str]
    completed_nodes: List[str]

# ========== 智能体实例 ==========
document_parser = DocumentParserAgent()
course_planner = CoursePlannerAgent()
content_generator = ContentGeneratorAgent()
quiz_generator = QuizGeneratorAgent()
summary_agent = SummaryAgent()

# ========== 节点函数 ==========
def parse_document(state: CourseState) -> CourseState:
    """文档解析节点"""
    print("🔄 执行: 文档解析")
    pdf_path = state.get("pdf_path")
    
    if pdf_path:
        chunks = document_parser.run(pdf_path)
    else:
        # 如果没有 PDF，生成模拟块
        chunks = [
            DocumentChunk(
                content=f"参考资料块 {i+1}: {state['topic']} 相关内容",
                page_number=i + 1,
                chunk_index=i
            )
            for i in range(3)
        ]
    
    return {
        **state,
        "document_chunks": chunks,
        "current_step": "parse_document_done"
    }

def plan_course(state: CourseState) -> CourseState:
    """课程规划节点"""
    print("🔄 执行: 课程规划")
    outline = course_planner.run(
        topic=state["topic"],
        target_level=state["target_level"],
        document_chunks=state.get("document_chunks")
    )
    
    # 收集所有需要处理的节点（章节和小节）
    nodes_to_process = []
    for chapter in outline:
        nodes_to_process.append(chapter.id)
        for section in chapter.children:
            nodes_to_process.append(section.id)
    
    return {
        **state,
        "outline": outline,
        "nodes_to_process": nodes_to_process,
        "completed_nodes": [],
        "current_step": "plan_course_done"
    }

def generate_content(state: CourseState) -> CourseState:
    """内容生成节点"""
    print("🔄 执行: 内容生成")
    outline = state["outline"]
    generated_contents = state.get("generated_contents", {})
    
    # 找到未处理的节点
    for chapter in outline:
        if chapter.id not in generated_contents:
            content = content_generator.run(chapter)
            generated_contents[chapter.id] = content
            chapter.content = content
        
        for section in chapter.children:
            if section.id not in generated_contents:
                content = content_generator.run(section)
                generated_contents[section.id] = content
                section.content = content
    
    return {
        **state,
        "outline": outline,
        "generated_contents": generated_contents,
        "current_step": "generate_content_done"
    }

def generate_quizzes(state: CourseState) -> CourseState:
    """测验生成节点"""
    print("🔄 执行: 测验生成")
    outline = state["outline"]
    generated_quizzes = state.get("generated_quizzes", {})
    
    # 为每个章节生成测验
    for chapter in outline:
        if chapter.id not in generated_quizzes:
            quiz = quiz_generator.run(chapter)
            generated_quizzes[chapter.id] = quiz
            chapter.quiz = quiz
        
        for section in chapter.children:
            if section.id not in generated_quizzes:
                quiz = quiz_generator.run(section)
                generated_quizzes[section.id] = quiz
                section.quiz = quiz
    
    return {
        **state,
        "outline": outline,
        "generated_quizzes": generated_quizzes,
        "current_step": "generate_quizzes_done"
    }

def summarize(state: CourseState) -> CourseState:
    """汇总节点"""
    print("🔄 执行: 汇总整合")
    final_course = summary_agent.run(
        outline=state["outline"],
        topic=state["topic"]
    )
    
    return {
        **state,
        "final_course": final_course,
        "current_step": "summarize_done"
    }

# ========== 条件边函数 ==========
def should_generate_content(state: CourseState) -> str:
    """判断是否需要生成内容"""
    if state.get("outline") and not state.get("generated_contents"):
        return "generate_content"
    return "generate_quizzes"

def should_generate_quizzes(state: CourseState) -> str:
    """判断是否需要生成测验"""
    if state.get("generated_contents") and not state.get("generated_quizzes"):
        return "generate_quizzes"
    return "summarize"

# ========== 构建工作流图 ==========
def build_workflow() -> StateGraph:
    """构建 LangGraph 状态图"""
    workflow = StateGraph(CourseState)
    
    # 添加节点
    workflow.add_node("parse_document", parse_document)
    workflow.add_node("plan_course", plan_course)
    workflow.add_node("generate_content", generate_content)
    workflow.add_node("generate_quizzes", generate_quizzes)
    workflow.add_node("summarize", summarize)
    
    # 添加边
    workflow.set_entry_point("parse_document")
    workflow.add_edge("parse_document", "plan_course")
    
    # 条件边：规划完成后决定下一步
    workflow.add_conditional_edges(
        "plan_course",
        should_generate_content,
        {
            "generate_content": "generate_content",
            "generate_quizzes": "generate_quizzes"
        }
    )
    
    # 内容生成完成后决定下一步
    workflow.add_conditional_edges(
        "generate_content",
        should_generate_quizzes,
        {
            "generate_quizzes": "generate_quizzes",
            "summarize": "summarize"
        }
    )
    
    # 测验生成完成后汇总
    workflow.add_edge("generate_quizzes", "summarize")
    
    # 汇总完成结束
    workflow.add_edge("summarize", END)
    
    return workflow

# ========== 编译工作流 ==========
def compile_workflow() -> Any:
    """编译工作流"""
    workflow = build_workflow()
    return workflow.compile()

# ========== 运行工作流 ==========
def run_workflow(
    topic: str,
    target_level: str = "beginner",
    pdf_path: Optional[str] = None
) -> Dict[str, Any]:
    """运行工作流"""
    app = compile_workflow()
    
    initial_state: CourseState = {
        "topic": topic,
        "target_level": target_level,
        "pdf_path": pdf_path,
        "document_chunks": [],
        "outline": [],
        "generated_contents": {},
        "generated_quizzes": {},
        "final_course": None,
        "current_step": "start",
        "nodes_to_process": [],
        "completed_nodes": []
    }
    
    print(f"🚀 开始运行课程生成工作流")
    print(f"主题: {topic}")
    print(f"目标水平: {target_level}")
    if pdf_path:
        print(f"PDF 路径: {pdf_path}")
    
    # 执行工作流
    result = app.invoke(initial_state)
    
    print("🎉 工作流执行完成")
    return result.get("final_course", {})

if __name__ == "__main__":
    # 示例运行
    final_course = run_workflow(
        topic="Python 编程入门",
        target_level="beginner",
        pdf_path=None
    )
    
    # 打印结果
    import json
    print("\n📊 生成的课程结构:")
    print(json.dumps(final_course, ensure_ascii=False, indent=2))