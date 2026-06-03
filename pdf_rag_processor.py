#!/usr/bin/env python3
"""
PDF RAG Processor - 为 OpenMAIC 实现 RAG 增强的 PDF 预处理功能

使用说明:
1. 设置环境变量: export DASHSCOPE_API_KEY=your-api-key (Linux/Mac) 或 set DASHSCOPE_API_KEY=your-api-key (Windows)
2. 安装依赖: pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
3. 运行脚本: python pdf_rag_processor.py --pdf path/to/your.pdf
"""

import os
import argparse
import sys
from typing import List, Dict, Any

# 导入依赖
try:
    from langchain.document_loaders import PyPDFLoader
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    from langchain.vectorstores import Chroma
    from langchain.embeddings.base import Embeddings
    from langchain.schema import Document
except ImportError:
    print("Error: 请先安装依赖")
    print("pip install langchain langchain-community chromadb pypdf -i https://pypi.tuna.tsinghua.edu.cn/simple")
    sys.exit(1)

# 自定义 DashScope Embedding 类
class DashScopeEmbeddings(Embeddings):
    """使用阿里云 DashScope Embedding 模型"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.environ.get("DASHSCOPE_API_KEY")
        if not self.api_key:
            raise ValueError("请设置环境变量 DASHSCOPE_API_KEY")
        
        try:
            from dashscope import Embedding
            self.embedding_client = Embedding
        except ImportError:
            print("Error: 请安装 dashscope")
            print("pip install dashscope -i https://pypi.tuna.tsinghua.edu.cn/simple")
            sys.exit(1)
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """批量生成文本向量"""
        try:
            response = self.embedding_client.call(
                model=self.embedding_client.Models.text_embedding_v1,
                input=texts
            )
            if response.status_code == 200:
                return [output['embedding'] for output in response.output['embeddings']]
            else:
                raise ValueError(f"API 调用失败: {response.message}")
        except Exception as e:
            raise RuntimeError(f"生成向量时出错: {str(e)}")
    
    def embed_query(self, text: str) -> List[float]:
        """生成单个查询向量"""
        return self.embed_documents([text])[0]

def load_pdf(pdf_path: str) -> List[Document]:
    """加载 PDF 文件"""
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF 文件不存在: {pdf_path}")
    
    loader = PyPDFLoader(pdf_path)
    documents = loader.load()
    print(f"✅ 成功加载 PDF，共 {len(documents)} 页")
    return documents

def split_documents(documents: List[Document], chunk_size: int = 500, chunk_overlap: int = 50) -> List[Document]:
    """将文档切分成语义块"""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""]
    )
    splits = text_splitter.split_documents(documents)
    print(f"✅ 文档切分完成，共 {len(splits)} 个语义块")
    return splits

def create_vector_db(documents: List[Document], persist_dir: str = "./chroma_db") -> Chroma:
    """创建或加载向量数据库"""
    embeddings = DashScopeEmbeddings()
    
    # 检查是否已存在向量库
    if os.path.exists(persist_dir):
        print(f"🔄 检测到已存在的向量库，正在加载...")
        db = Chroma(persist_directory=persist_dir, embedding_function=embeddings)
        # 添加新文档
        db.add_documents(documents)
    else:
        print(f"🆕 创建新的向量库...")
        db = Chroma.from_documents(
            documents=documents,
            embedding=embeddings,
            persist_directory=persist_dir
        )
    
    db.persist()
    print(f"✅ 向量库已保存到 {persist_dir}")
    return db

def query_vector_db(query: str, persist_dir: str = "./chroma_db", top_k: int = 3) -> List[Dict[str, Any]]:
    """从向量库中检索相关文档"""
    if not os.path.exists(persist_dir):
        raise FileNotFoundError(f"向量库不存在，请先运行预处理脚本")
    
    embeddings = DashScopeEmbeddings()
    db = Chroma(persist_directory=persist_dir, embedding_function=embeddings)
    
    results = db.similarity_search_with_score(query, k=top_k)
    
    return [
        {
            "content": doc.page_content,
            "score": score,
            "metadata": doc.metadata
        }
        for doc, score in results
    ]

def main():
    parser = argparse.ArgumentParser(description="PDF RAG 预处理脚本")
    subparsers = parser.add_subparsers(dest="command", help="命令")
    
    # 预处理命令
    preprocess_parser = subparsers.add_parser("preprocess", help="预处理 PDF 文件")
    preprocess_parser.add_argument("--pdf", required=True, help="PDF 文件路径")
    preprocess_parser.add_argument("--chunk_size", type=int, default=500, help="块大小")
    preprocess_parser.add_argument("--chunk_overlap", type=int, default=50, help="重叠大小")
    preprocess_parser.add_argument("--db_dir", default="./chroma_db", help="向量库目录")
    
    # 查询命令
    query_parser = subparsers.add_parser("query", help="查询向量库")
    query_parser.add_argument("--query", required=True, help="查询语句")
    query_parser.add_argument("--top_k", type=int, default=3, help="返回结果数量")
    query_parser.add_argument("--db_dir", default="./chroma_db", help="向量库目录")
    
    args = parser.parse_args()
    
    if args.command == "preprocess":
        # 检查 API Key
        if not os.environ.get("DASHSCOPE_API_KEY"):
            print("❌ 错误: 请设置环境变量 DASHSCOPE_API_KEY")
            sys.exit(1)
        
        print(f"📄 开始处理 PDF: {args.pdf}")
        documents = load_pdf(args.pdf)
        splits = split_documents(documents, args.chunk_size, args.chunk_overlap)
        create_vector_db(splits, args.db_dir)
        print("🎉 PDF 预处理完成!")
    
    elif args.command == "query":
        # 检查 API Key
        if not os.environ.get("DASHSCOPE_API_KEY"):
            print("❌ 错误: 请设置环境变量 DASHSCOPE_API_KEY")
            sys.exit(1)
        
        print(f"🔍 查询: {args.query}")
        results = query_vector_db(args.query, args.db_dir, args.top_k)
        
        print(f"\n📊 检索到 {len(results)} 个相关文档:")
        for i, result in enumerate(results, 1):
            print(f"\n--- 结果 {i} (相似度: {1 - result['score']:.4f}) ---")
            print(f"页码: {result['metadata'].get('page', '未知')}")
            print(f"内容:\n{result['content'][:500]}...")
    
    else:
        parser.print_help()

if __name__ == "__main__":
    main()