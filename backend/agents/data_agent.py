"""
DataAgent 主模块
使用 LangChain 1.0 create_agent 创建 Agent 并协调工具执行
"""
import json
from typing import Optional, Dict, Any, AsyncIterator, List
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from services.llm_service import llm_service
from services.sse_service import (
    MessageType, SSEMessage, ContentType, ContentBlock,
    build_text_block, build_table_block, build_chart_block, 
    build_html_block, build_metrics_block
)
from agents.tools.intent_tool import recognize_intent, IntentType, IntentResult
from agents.tools.sql_tool import execute_sql_query, SQLResult
from agents.tools.attribution_tool import analyze_attribution, AttributionResult
from agents.tools.report_tool import generate_report, ReportResult


# Agent 系统提示词
AGENT_SYSTEM_PROMPT = """你是一个专业的数据分析助手 DataAgent。你可以帮助用户：
1. 查询和统计数据（问数）
2. 分析数据变化的原因（归因分析）
3. 生成数据分析报告

你的工作流程：
1. 首先理解用户的问题，识别其意图
2. 根据意图调用相应的工具
3. 整理结果并以清晰易懂的方式回答用户

回答要求：
- 使用中文
- 数据准确，有数据支撑
- 简洁易懂，适合非技术用户
- 如果涉及数据，请展示具体数字
- 如果无法回答，请诚实说明原因

你可以使用以下工具：
- recognize_intent: 识别用户意图
- execute_sql_query: 执行 SQL 查询
- analyze_attribution: 进行归因分析
- generate_report: 生成分析报告

请根据用户的问题选择合适的工具并给出回答。"""


class DataAgent:
    """DataAgent 主类"""
    
    def __init__(self):
        self.llm = llm_service.llm
        self.tools = self._get_tools()
        self.agent = self._create_agent()
    
    def _get_tools(self) -> List:
        """获取工具列表（工具已使用 @tool 装饰器定义）"""
        return [
            recognize_intent,
            execute_sql_query,
            analyze_attribution,
            generate_report,
        ]
    
    def _create_agent(self):
        """使用 LangChain 1.0 create_agent 创建 Agent"""
        return create_agent(
            model=self.llm,
            tools=self.tools,
            system_prompt=AGENT_SYSTEM_PROMPT,
        )
    
    def process_question(self, question: str, chat_history: List = None) -> Dict[str, Any]:
        """
        处理用户问题（同步版本）
        
        Args:
            question: 用户问题
            chat_history: 对话历史
        
        Returns:
            处理结果
        """
        if chat_history is None:
            chat_history = []
        
        try:
            # LangChain 1.0 使用 messages 格式
            messages = chat_history + [HumanMessage(content=question)]
            result = self.agent.invoke({"messages": messages})
            
            # 提取最终回答
            output = result.get("messages", [])[-1] if result.get("messages") else ""
            if hasattr(output, 'content'):
                output = output.content
            
            return {
                "success": True,
                "answer": output,
                "intermediate_steps": result.get("intermediate_steps", [])
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "answer": f"处理问题时发生错误: {str(e)}"
            }
    
    async def process_question_stream(
        self, 
        question: str, 
        chat_history: List = None
    ) -> AsyncIterator[SSEMessage]:
        """
        流式处理用户问题
        
        Args:
            question: 用户问题
            chat_history: 对话历史
        
        Yields:
            SSE 消息
        """
        if chat_history is None:
            chat_history = []
        
        try:
            # 步骤1: 意图识别
            yield SSEMessage(type=MessageType.THINKING, content="正在分析您的问题...")
            
            intent_result = recognize_intent.invoke({"question": question})
            intent_data = intent_result if isinstance(intent_result, dict) else intent_result
            
            yield SSEMessage(
                type=MessageType.INTENT, 
                content=intent_data.get("intent", "unknown"),
                metadata={"confidence": intent_data.get("confidence", 0)}
            )
            
            intent = intent_data.get("intent", "unknown")
            
            # 步骤2: 根据意图执行不同逻辑
            if intent == IntentType.QUERY.value:
                # 问数：执行 SQL 查询
                yield SSEMessage(type=MessageType.THINKING, content="正在生成查询...")

                sql_result = execute_sql_query.invoke({"question": question})
                sql_data = sql_result if isinstance(sql_result, dict) else sql_result

                if sql_data.get("success"):
                    # 发送 SQL 调试信息
                    yield SSEMessage(type=MessageType.SQL, content=sql_data.get("sql", ""))
                    
                    data = sql_data.get("data", [])
                    
                    # 生成内容块
                    content_blocks = self._build_query_content_blocks(question, sql_data)
                    
                    # 发送各内容块
                    for block in content_blocks:
                        yield SSEMessage(
                            type=MessageType.CONTENT,
                            content=block.to_dict()
                        )
                else:
                    yield SSEMessage(type=MessageType.ERROR, content=sql_data.get("error", "查询失败"))

            elif intent == IntentType.ATTRIBUTION.value:
                # 归因分析
                yield SSEMessage(type=MessageType.THINKING, content="正在进行归因分析...")

                time_range = intent_data.get("time_range")
                attr_result = analyze_attribution.invoke({
                    "question": question,
                    "time_range": time_range
                })
                attr_data = attr_result if isinstance(attr_result, dict) else attr_result

                if attr_data.get("success"):
                    # 发送分析摘要文本
                    if attr_data.get("summary"):
                        yield SSEMessage(
                            type=MessageType.CONTENT,
                            content=build_text_block(
                                attr_data.get("summary", ""),
                                title="分析摘要"
                            ).to_dict()
                        )
                    
                    # 发送影响因素表格
                    factors = attr_data.get("factors", [])
                    if factors:
                        columns = [
                            {"key": "factor", "label": "因素", "type": "string"},
                            {"key": "contribution", "label": "贡献度", "type": "percent"},
                            {"key": "impact", "label": "影响方向", "type": "string"}
                        ]
                        yield SSEMessage(
                            type=MessageType.CONTENT,
                            content=build_table_block(
                                columns=columns,
                                rows=factors,
                                title="影响因素分析"
                            ).to_dict()
                        )
                    
                    # 发送详细分析
                    if attr_data.get("details"):
                        yield SSEMessage(
                            type=MessageType.CONTENT,
                            content=build_text_block(
                                attr_data.get("details", ""),
                                title="详细分析"
                            ).to_dict()
                        )
                else:
                    yield SSEMessage(type=MessageType.ERROR, content=attr_data.get("error", "分析失败"))

            elif intent == IntentType.REPORT.value:
                # 报告生成
                yield SSEMessage(type=MessageType.THINKING, content="正在生成报告...")

                time_range = intent_data.get("time_range")
                report_result = generate_report.invoke({
                    "question": question,
                    "time_range": time_range
                })
                report_data = report_result if isinstance(report_result, dict) else report_result

                if report_data.get("success"):
                    # 发送 HTML 报告
                    yield SSEMessage(
                        type=MessageType.CONTENT,
                        content=build_html_block(
                            report_data.get("content", ""),
                            title=report_data.get("title", "分析报告")
                        ).to_dict()
                    )
                else:
                    yield SSEMessage(type=MessageType.ERROR, content=report_data.get("error", "报告生成失败"))

            else:
                # 无法识别意图，尝试使用 Agent 处理
                yield SSEMessage(type=MessageType.THINKING, content="正在处理您的问题...")

                result = self.process_question(question, chat_history)
                if result.get("success"):
                    yield SSEMessage(
                        type=MessageType.CONTENT,
                        content=build_text_block(result.get("answer", "")).to_dict()
                    )
                else:
                    yield SSEMessage(type=MessageType.ERROR, content=result.get("error", "处理失败"))
            
            # 完成
            yield SSEMessage(type=MessageType.DONE, content="")
            
        except Exception as e:
            yield SSEMessage(type=MessageType.ERROR, content=f"处理异常: {str(e)}")
            yield SSEMessage(type=MessageType.DONE, content="")
    
    def _build_query_content_blocks(
        self, 
        question: str, 
        sql_result: Dict[str, Any]
    ) -> List[ContentBlock]:
        """
        构建查询结果的内容块列表
        
        Args:
            question: 用户问题
            sql_result: SQL 查询结果
        
        Returns:
            内容块列表
        """
        blocks = []
        data = sql_result.get("data", [])
        sql = sql_result.get("sql", "")
        
        if not data:
            blocks.append(build_text_block("没有查询到相关数据。"))
            return blocks
        
        # 分析数据类型，决定展示方式
        if len(data) == 1 and len(data[0]) == 1:
            # 单值结果：展示为指标卡片
            value = list(data[0].values())[0]
            key = list(data[0].keys())[0]
            
            # 确定格式
            if isinstance(value, float):
                format_type = "currency" if "amount" in key.lower() or "sales" in key.lower() else "number"
            else:
                format_type = "number"
            
            blocks.append(build_metrics_block([{
                "label": key,
                "value": value,
                "format": format_type
            }]))
            
        elif len(data) == 1:
            # 单行多列：展示为文本描述
            row = data[0]
            parts = []
            for k, v in row.items():
                if isinstance(v, float):
                    parts.append(f"**{k}**: {v:,.2f}")
                elif isinstance(v, int):
                    parts.append(f"**{k}**: {v:,}")
                else:
                    parts.append(f"**{k}**: {v}")
            blocks.append(build_text_block("\n".join(parts)))
            
        else:
            # 多行结果：展示表格和图表
            total = len(data)
            headers = list(data[0].keys())
            
            # 构建列定义
            columns = []
            for h in headers:
                col_type = "string"
                col_format = None
                
                # 根据列名推断类型
                if any(kw in h.lower() for kw in ["amount", "sales", "revenue", "金额", "销售"]):
                    col_type = "number"
                    col_format = "currency"
                elif any(kw in h.lower() for kw in ["rate", "ratio", "percent", "率", "比"]):
                    col_type = "number"
                    col_format = "percent"
                elif any(kw in h.lower() for kw in ["count", "quantity", "num", "数", "量"]):
                    col_type = "number"
                elif any(kw in h.lower() for kw in ["date", "time", "日期", "时间"]):
                    col_type = "date"
                
                columns.append({
                    "key": h,
                    "label": h,
                    "type": col_type,
                    "format": col_format
                })
            
            # 发送表格
            blocks.append(build_table_block(
                columns=columns,
                rows=data[:100],  # 限制100行
                title=f"查询结果（共 {total} 条记录）",
                summary=f"共查询到 {total} 条记录"
            ))
            
            # 如果数据适合图表，自动生成图表
            if len(headers) >= 2 and len(data) <= 20:
                # 找出数值列和分类列
                category_col = None
                value_col = None
                
                for col in columns:
                    if col["type"] == "string" and not category_col:
                        category_col = col["key"]
                    elif col["type"] == "number" and not value_col:
                        value_col = col["key"]
                
                if category_col and value_col:
                    # 准备图表数据
                    chart_data = [
                        {category_col: row.get(category_col), value_col: row.get(value_col)}
                        for row in data[:10]
                    ]
                    
                    blocks.append(build_chart_block(
                        chart_type="bar",
                        title="数据可视化",
                        dataset=chart_data,
                        x_axis={"key": category_col, "label": category_col},
                        y_axis={"key": value_col, "label": value_col}
                    ))
        
        return blocks


# 全局 Agent 实例
data_agent = DataAgent()
