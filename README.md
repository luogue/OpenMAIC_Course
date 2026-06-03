# OpenMAIC 课程质量提升与 Academy LMS 接入方案

## 一、问题分析

### 现象
上传精品 PDF 后，OpenMAIC 生成的课程内容与原文严重偏离。

### 根因

1. **PDF 解析简单切块**：长文本在模型长窗口中信息稀释，关键内容丢失。
2. **单一模型耦合度高**：承担"理解 PDF → 规划大纲 → 写内容 → 出考题"全部任务，难以调优。
3. **提示词未结构化**：模型自由发挥空间大，输出不可控。
4. **无法动态适配**：无法根据用户水平/目标动态调整课程难度与风格。

## 二、质量提升方案

### 1. RAG 增强的 PDF 预处理（核心优化）

**思路**：PDF → 语义切块 → 向量化 → 存入 Chroma

**实现**：
- 生成前：根据用户输入，检索最相关的 Top-K 块
- 将原文片段作为上下文喂给模型

**效果**：让模型"有据可依"，避免凭空捏造，显著降低幻觉。

**核心代码** (`pdf_rag_processor.py`)：
```python
# 使用千问 Embedding 生成向量
class DashScopeEmbeddings:
    def embed_documents(self, texts):
        response = self.embedding_client.call(
            model=self.embedding_client.Models.text_embedding_v1,
            input=texts
        )
        return [output['embedding'] for output in response.output['embeddings']]
```

### 2. 结构化提示词工程

**模板**：角色 + 目标 + 约束 + 步骤 + 输入

```python
def build_prompt(self, role, goal, constraints, steps, input_data):
    return f"""
你是一位专业的{role}。

## 目标
{goal}

## 约束
{chr(10).join(f"- {c}" for c in constraints)}

## 执行步骤
{chr(10).join(f"{i+1}. {s}" for i, s in enumerate(steps))}

## 输入
{input_data}
"""
```

### 3. 模型参数调优

- `temperature` 设置为 0.2~0.5 → 提高确定性
- 若使用千问，开启 `enable_search=True` 增强事实性

### 4. 工作流模块化拆分（LangGraph 重写）

拆分为独立智能体：

| Agent | 功能 | 输入 | 输出 |
|-------|------|------|------|
| DocumentParserAgent | PDF 解析 | PDF 路径 | 文本块列表 |
| LearnerProfileAgent | 学情分析 | 用户水平/目标 | 难度系数+教学模板 |
| CoursePlannerAgent | 生成大纲 | 主题+模板 | 结构化课程大纲 |
| ContentGeneratorAgent | 内容生成 | 大纲节点 | 详细教学内容 |
| QuizGeneratorAgent | 测验生成 | 章节内容 | 随堂练习题 |

**编排**：LangGraph 定义状态图，支持并行执行。

## 三、动态适配能力

### 学情分析 Agent

接收用户输入的"水平（初级/中级/高级）"和"目标（考试/项目/兴趣）"，输出推荐的教学模板与难度系数。

### 动态模板

内置多套模板（如"零基础项目驱动""进阶理论推导"），根据分析结果拼接到提示词中。

```python
TEACHING_TEMPLATES = {
    "beginner_project": {
        "name": "零基础项目驱动",
        "prompt_snippet": """
- 使用简单易懂的语言
- 每章包含一个小型实践项目
- 代码示例详细注释
"""
    },
    "advanced_research": {
        "name": "高级研究导向",
        "prompt_snippet": """
- 深入原理推导
- 引用经典论文和研究
- 鼓励批判性思考
"""
    }
}
```

### 内容长度/深度自适应

| 难度系数 | 内容长度 | 示例数量 | 进阶内容 |
|----------|----------|----------|----------|
| 1-2 | 200-300 字 | 基础 | 无 |
| 3-5 | 500-800 字 | 进阶+最佳实践 | 参考资料 |

## 四、接入 Academy LMS（WordPress 插件）

### 1. 集成方案

开发自定义 WordPress 插件 `ai-course-generator`，在课程创建页面增加"AI 生成课程"按钮。

### 2. 数据流转

```
用户输入主题 → WordPress AJAX → OpenMAIC API → 返回课程 JSON → 解析并创建课程
```

### 3. 用户操作流程

1. 教师输入主题 + 选择水平/目标
2. 点击"AI 生成课程"按钮
3. 等待数秒
4. 课程自动生成并保存到 Academy LMS

## 五、后续迭代方向

1. **LangSmith 追踪**：记录每次生成的提示词、输出、token 消耗
2. **用户反馈闭环**：在课程预览页增加"👍 / 👎"，收集正负样本
3. **模型可插拔**：当前使用千问，未来可无缝替换为 GPT-5、Gemini 等

## 六、验证成果

**已成功在本地运行 OpenMAIC**，输入主题"Python 入门"，生成完整课程 JSON。

### 查看生成结果

课程生成结果已保存至：[course_output.json](./course_output.json)

**课程信息**：
- 场景数量：8 个
- 文件大小：~80 KB
- 课程主题：Python 编程入门

**生成的课程结构**：
1. 欢迎学习 Python 编程入门
2. Python 基础语法入门
3. 变量与数据类型
4. 核心概念：条件判断与运算符
5. 流程控制：循环结构
6. 实战练习：Python 编程
7. 进阶学习建议
8. 下一步学习建议

### 本地运行命令

```bash
# 1. 设置环境变量
export DASHSCOPE_API_KEY=your-api-key

# 2. 安装依赖
pnpm install

# 3. 启动服务
pnpm dev

# 4. 访问 http://localhost:3000
```

### Python 环境运行

```bash
# 1. 安装 Python 依赖
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 2. 预处理 PDF
python pdf_rag_processor.py preprocess --pdf your_document.pdf

# 3. 测试检索
python pdf_rag_processor.py query --query "Python 入门" --top_k 3

# 4. 运行多智能体工作流
python run.py --topic "Python 编程入门" --level beginner --goal "快速入门"
```

---

**总结**：本方案从"信息提取""提示词控制""系统架构""动态适配"四个层面系统性地提升课程质量，并提供了可落地的 LMS 集成路径。
