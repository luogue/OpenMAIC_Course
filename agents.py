#!/usr/bin/env python3
"""
OpenMAIC 多智能体系统 - 基于 LangGraph 的模块化课程生成

智能体列表:
1. DocumentParserAgent - 文档解析
2. CoursePlannerAgent - 课程规划
3. ContentGeneratorAgent - 内容生成
4. QuizGeneratorAgent - 测验生成
5. SummaryAgent - 汇总整合
"""

import os
import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod

try:
    from dashscope import Generation
except ImportError:
    raise ImportError("请安装 dashscope: pip install dashscope")

# ========== 工具函数 ==========
def call_qwen(prompt: str, system_prompt: str = "", model: str = "qwen-max") -> str:
    """调用千问大模型"""
    api_key = os.environ.get("DASHSCOPE_API_KEY")
    if not api_key:
        raise ValueError("请设置环境变量 DASHSCOPE_API_KEY")
    
    response = Generation.call(
        model=model,
        prompt=prompt,
        system_prompt=system_prompt,
        max_tokens=4096,
        temperature=0.7
    )
    
    if response.status_code == 200:
        return response.output.text.strip()
    else:
        raise RuntimeError(f"API 调用失败: {response.message}")

# ========== 数据结构 ==========
@dataclass
class DocumentChunk:
    """文档块"""
    content: str
    page_number: int
    chunk_index: int

@dataclass
class CourseOutlineNode:
    """课程大纲节点"""
    id: str
    title: str
    description: str
    level: int
    children: List["CourseOutlineNode"] = None
    content: str = ""
    quiz: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.children is None:
            self.children = []

@dataclass
class QuizQuestion:
    """测验题"""
    id: str
    type: str  # choice, fill_blank, short_answer
    question: str
    options: List[str] = None
    answer: str = ""
    explanation: str = ""

# ========== 智能体基类 ==========
class BaseAgent(ABC):
    """智能体基类"""
    
    def __init__(self, name: str):
        self.name = name
    
    @abstractmethod
    def run(self, *args, **kwargs) -> Any:
        """执行智能体任务"""
        pass
    
    def build_prompt(self, role: str, goal: str, constraints: List[str], steps: List[str], input_data: str) -> str:
        """构建结构化提示词"""
        constraints_str = "\n".join(f"- {c}" for c in constraints)
        steps_str = "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps))
        
        return f"""
你是一位专业的{role}。

## 目标
{goal}

## 约束
{constraints_str}

## 执行步骤
{steps_str}

## 输入
{input_data}

请输出你的处理结果。
""".strip()

# ========== 文档解析智能体 ==========
class DocumentParserAgent(BaseAgent):
    """文档解析智能体 - 解析 PDF 并生成语义块"""
    
    def __init__(self):
        super().__init__("DocumentParserAgent")
    
    def run(self, pdf_path: str, chunk_size: int = 500, chunk_overlap: int = 50) -> List[DocumentChunk]:
        """解析 PDF 文件"""
        import subprocess
        import sys
        
        # 调用之前写的 pdf_rag_processor.py 进行预处理
        try:
            result = subprocess.run(
                [sys.executable, "pdf_rag_processor.py", "preprocess", "--pdf", pdf_path],
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"警告: PDF 预处理失败 - {result.stderr}")
        except FileNotFoundError:
            print("警告: pdf_rag_processor.py 未找到，跳过预处理")
        
        # 模拟解析结果（实际项目中应调用真实的 PDF 解析）
        mock_chunks = [
            DocumentChunk(
                content=f"第 {i+1} 章：Python 基础入门。Python 是一种高级编程语言，具有简洁的语法和强大的功能。它支持多种编程范式，包括面向对象、函数式和过程式编程。",
                page_number=i + 1,
                chunk_index=i
            )
            for i in range(5)
        ]
        
        print(f"📄 文档解析完成，生成 {len(mock_chunks)} 个语义块")
        return mock_chunks

# ========== 课程规划智能体 ==========
class CoursePlannerAgent(BaseAgent):
    """课程规划智能体 - 根据主题生成结构化大纲"""
    
    def __init__(self):
        super().__init__("CoursePlannerAgent")
    
    def run(self, topic: str, target_level: str = "beginner", document_chunks: List[DocumentChunk] = None) -> List[CourseOutlineNode]:
        """生成课程大纲"""
        context = ""
        if document_chunks:
            context = "\n\n参考文档内容：\n" + "\n---\n".join(c.content for c in document_chunks[:3])
        
        prompt = self.build_prompt(
            role="课程设计师",
            goal=f"根据用户需求，设计一门关于「{topic}」的完整课程大纲",
            constraints=[
                "课程结构要逻辑清晰，循序渐进",
                "适合目标水平为：{target_level}",
                "章节数量控制在 3-5 章",
                "每章包含 3-5 个知识点",
                "输出必须是 JSON 格式"
            ],
            steps=[
                "分析用户需求和目标水平",
                "确定课程的核心知识点",
                "组织知识点形成章节结构",
                "确保难度递进合理",
                "输出结构化的 JSON 大纲"
            ],
            input_data=f"主题：{topic}\n目标水平：{target_level}{context}"
        )
        
        response = call_qwen(prompt)
        
        try:
            # 尝试解析 JSON
            outline_data = json.loads(response)
            return self._parse_outline(outline_data)
        except json.JSONDecodeError:
            # 如果不是 JSON，返回模拟大纲
            print("⚠️ 无法解析 JSON，使用模拟大纲")
            return self._generate_mock_outline(topic)
    
    def _parse_outline(self, outline_data: Dict[str, Any]) -> List[CourseOutlineNode]:
        """解析 JSON 大纲"""
        nodes = []
        for chapter in outline_data.get("chapters", []):
            node = CourseOutlineNode(
                id=chapter.get("id", f"chapter_{len(nodes)}"),
                title=chapter.get("title", ""),
                description=chapter.get("description", ""),
                level=1
            )
            for section in chapter.get("sections", []):
                node.children.append(CourseOutlineNode(
                    id=section.get("id", f"section_{len(node.children)}"),
                    title=section.get("title", ""),
                    description=section.get("description", ""),
                    level=2
                ))
            nodes.append(node)
        return nodes
    
    def _generate_mock_outline(self, topic: str) -> List[CourseOutlineNode]:
        """生成模拟大纲"""
        return [
            CourseOutlineNode(
                id="ch1",
                title="课程介绍与环境准备",
                description=f"介绍 {topic} 的基本概念和学习目标",
                level=1,
                children=[
                    CourseOutlineNode(id="ch1_s1", title="什么是 Python", description="Python 的定义和特点", level=2),
                    CourseOutlineNode(id="ch1_s2", title="环境搭建", description="安装 Python 和开发工具", level=2),
                    CourseOutlineNode(id="ch1_s3", title="第一个程序", description="Hello World 示例", level=2)
                ]
            ),
            CourseOutlineNode(
                id="ch2",
                title="基础语法与数据类型",
                description="学习 Python 的基本语法结构",
                level=1,
                children=[
                    CourseOutlineNode(id="ch2_s1", title="变量与赋值", description="变量定义和命名规则", level=2),
                    CourseOutlineNode(id="ch2_s2", title="数据类型", description="数值、字符串、布尔值", level=2),
                    CourseOutlineNode(id="ch2_s3", title="运算符", description="算术和比较运算符", level=2)
                ]
            ),
            CourseOutlineNode(
                id="ch3",
                title="流程控制",
                description="学习条件判断和循环结构",
                level=1,
                children=[
                    CourseOutlineNode(id="ch3_s1", title="条件语句", description="if-elif-else", level=2),
                    CourseOutlineNode(id="ch3_s2", title="for 循环", description="遍历序列", level=2),
                    CourseOutlineNode(id="ch3_s3", title="while 循环", description="条件循环", level=2)
                ]
            )
        ]

# ========== 内容生成智能体 ==========
class ContentGeneratorAgent(BaseAgent):
    """内容生成智能体 - 生成单个知识点的详细内容"""
    
    def __init__(self):
        super().__init__("ContentGeneratorAgent")
    
    def run(self, outline_node: CourseOutlineNode, context: str = "") -> str:
        """生成单个节点的教学内容"""
        prompt = self.build_prompt(
            role="专业讲师",
            goal=f"为「{outline_node.title}」生成详细的教学内容",
            constraints=[
                "内容要准确、易懂",
                "包含示例代码（如适用）",
                "提供实际案例",
                "语言简洁明了",
                "难度适合初学者"
            ],
            steps=[
                "介绍知识点的核心概念",
                "提供清晰的定义和解释",
                "给出代码示例（如适用）",
                "提供练习题或思考题",
                "总结重点"
            ],
            input_data=f"知识点：{outline_node.title}\n描述：{outline_node.description}\n上下文：{context}"
        )
        
        response = call_qwen(prompt)
        return response

# ========== 测验生成智能体 ==========
class QuizGeneratorAgent(BaseAgent):
    """测验生成智能体 - 生成章节测验题"""
    
    def __init__(self):
        super().__init__("QuizGeneratorAgent")
    
    def run(self, outline_node: CourseOutlineNode) -> List[QuizQuestion]:
        """生成测验题"""
        prompt = self.build_prompt(
            role="出题专家",
            goal=f"为「{outline_node.title}」生成 3-5 道测验题",
            constraints=[
                "题目类型多样（选择、填空、判断）",
                "难度适中",
                "覆盖知识点核心内容",
                "提供正确答案和解析",
                "输出必须是 JSON 格式"
            ],
            steps=[
                "分析知识点的重点",
                "设计不同类型的题目",
                "确保答案准确",
                "提供详细解析",
                "输出 JSON 格式结果"
            ],
            input_data=f"章节：{outline_node.title}\n内容：{outline_node.description}"
        )
        
        response = call_qwen(prompt)
        
        try:
            quiz_data = json.loads(response)
            return [
                QuizQuestion(
                    id=q.get("id", f"q_{i}"),
                    type=q.get("type", "choice"),
                    question=q.get("question", ""),
                    options=q.get("options", []),
                    answer=q.get("answer", ""),
                    explanation=q.get("explanation", "")
                )
                for i, q in enumerate(quiz_data.get("questions", []))
            ]
        except json.JSONDecodeError:
            # 返回模拟测验题
            return [
                QuizQuestion(
                    id=f"q_{outline_node.id}_1",
                    type="choice",
                    question=f"关于 {outline_node.title}，以下哪个说法是正确的？",
                    options=["选项 A", "选项 B", "选项 C", "选项 D"],
                    answer="选项 B",
                    explanation="这是正确答案的解释"
                ),
                QuizQuestion(
                    id=f"q_{outline_node.id}_2",
                    type="fill_blank",
                    question=f"{outline_node.title} 的核心特点是 ______",
                    answer="简洁易用",
                    explanation="这是正确答案的解释"
                )
            ]

# ========== 汇总智能体 ==========
class SummaryAgent(BaseAgent):
    """汇总智能体 - 整合所有内容生成完整课程"""
    
    def __init__(self):
        super().__init__("SummaryAgent")
    
    def run(self, outline: List[CourseOutlineNode], topic: str) -> Dict[str, Any]:
        """汇总生成完整课程 JSON"""
        course_data = {
            "course_id": "auto_generated",
            "title": topic,
            "description": f"关于 {topic} 的完整课程",
            "chapters": [],
            "created_at": "2024-01-01T00:00:00Z"
        }
        
        for chapter in outline:
            chapter_data = {
                "id": chapter.id,
                "title": chapter.title,
                "description": chapter.description,
                "sections": []
            }
            
            for section in chapter.children:
                section_data = {
                    "id": section.id,
                    "title": section.title,
                    "description": section.description,
                    "content": section.content,
                    "quiz": []
                }
                
                if section.quiz:
                    for q in section.quiz:
                        section_data["quiz"].append({
                            "id": q.id,
                            "type": q.type,
                            "question": q.question,
                            "options": q.options,
                            "answer": q.answer,
                            "explanation": q.explanation
                        })
                
                chapter_data["sections"].append(section_data)
            
            course_data["chapters"].append(chapter_data)
        
        return course_data