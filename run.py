#!/usr/bin/env python3
"""
OpenMAIC LangGraph 工作流入口脚本

使用说明:
1. 设置环境变量: export DASHSCOPE_API_KEY=your-api-key
2. 安装依赖: pip install -r requirements.txt
3. 运行: python run.py --topic "Python入门" --level beginner

参数:
--topic: 课程主题（必填）
--level: 目标水平（beginner/intermediate/advanced）
--pdf: PDF 文件路径（可选）
--output: 输出 JSON 文件路径（可选）
"""

import os
import json
import argparse
import sys

# 检查环境变量
if not os.environ.get("DASHSCOPE_API_KEY"):
    print("❌ 错误: 请设置环境变量 DASHSCOPE_API_KEY")
    print("示例: export DASHSCOPE_API_KEY=your-api-key (Linux/Mac)")
    print("示例: set DASHSCOPE_API_KEY=your-api-key (Windows)")
    sys.exit(1)

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from workflow import run_workflow

def main():
    parser = argparse.ArgumentParser(description="OpenMAIC 课程生成工作流")
    parser.add_argument("--topic", required=True, help="课程主题")
    parser.add_argument("--level", default="beginner", choices=["beginner", "intermediate", "advanced"], help="目标水平")
    parser.add_argument("--pdf", help="PDF 文件路径（可选）")
    parser.add_argument("--output", help="输出 JSON 文件路径（可选）")
    
    args = parser.parse_args()
    
    # 验证 PDF 路径
    if args.pdf and not os.path.exists(args.pdf):
        print(f"❌ 错误: PDF 文件不存在: {args.pdf}")
        sys.exit(1)
    
    # 运行工作流
    try:
        print("=" * 60)
        print("🎯 OpenMAIC 多智能体课程生成系统")
        print("=" * 60)
        print(f"主题: {args.topic}")
        print(f"目标水平: {args.level}")
        if args.pdf:
            print(f"参考文档: {args.pdf}")
        print("-" * 60)
        
        final_course = run_workflow(
            topic=args.topic,
            target_level=args.level,
            pdf_path=args.pdf
        )
        
        print("-" * 60)
        print("✅ 课程生成成功!")
        
        # 打印课程摘要
        print("\n📋 课程摘要:")
        print(f"标题: {final_course.get('title', '未知')}")
        print(f"章节数: {len(final_course.get('chapters', []))}")
        
        total_sections = 0
        for chapter in final_course.get('chapters', []):
            sections = chapter.get('sections', [])
            total_sections += len(sections)
            print(f"  • {chapter.get('title', '未命名章节')}: {len(sections)} 个小节")
        
        print(f"总小节数: {total_sections}")
        
        # 保存输出
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(final_course, f, ensure_ascii=False, indent=2)
            print(f"\n📁 课程已保存到: {args.output}")
        
        # 交互式预览
        print("\n🔍 是否查看课程详情? (y/n)")
        choice = input().strip().lower()
        if choice == 'y' or choice == 'yes':
            print("\n" + "=" * 60)
            print(json.dumps(final_course, ensure_ascii=False, indent=2))
            print("=" * 60)
        
    except Exception as e:
        print(f"❌ 运行失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()