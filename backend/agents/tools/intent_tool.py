"""
意图识别工具
识别用户问题的意图类型并提取参数
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from enum import Enum

from services.llm_service import llm_service


class IntentType(str, Enum):
    """意图类型"""
    QUERY = "query"              # 问数
    ATTRIBUTION = "attribution"  # 数据归因分析
    REPORT = "report"            # 报告生成
    UNKNOWN = "unknown"          # 无法识别


class IntentResult(BaseModel):
    """意图识别结果"""
    intent: IntentType = Field(description="意图类型")
    metrics: List[str] = Field(default_factory=list, description="关注的指标，如销售额、用户数等")
    dimensions: List[str] = Field(default_factory=list, description="分析维度，如区域、时间等")
    time_range: Optional[str] = Field(default=None, description="时间范围，如 2024-01、2024-Q1")
    filters: Dict[str, Any] = Field(default_factory=dict, description="过滤条件")
    confidence: float = Field(default=0.0, description="置信度")


# 意图识别系统提示词
INTENT_SYSTEM_PROMPT = """你是一个数据分析意图识别专家。分析用户的问题，识别其意图类型并提取关键参数。

意图类型说明：
1. query（问数）：用户希望查询特定数据或进行简单的数据统计
   - 例如："2024年1月销售额是多少？"、"各区域客单价对比？"、"最近一个月新增用户数"
   
2. attribution（数据归因分析）：用户希望探究数据变化的原因，通常涉及同比、环比、异常分析
   - 例如："为什么2月销售额环比下降10%？"、"新增用户数增长的核心因素是什么？"、"分析销售额下降的原因"
   
3. report（报告生成）：用户希望生成结构化的数据分析报告
   - 例如："生成2024年Q1运营数据报告"、"输出月度用户留存分析报告"

请根据用户问题，返回结构化的意图识别结果。注意：
- metrics: 提取用户关注的指标（销售额、用户数、订单数、客单价等）
- dimensions: 提取分析维度（区域、产品类别、用户等级、时间等）
- time_range: 提取时间范围，标准化格式（YYYY、YYYY-MM、YYYY-Q1等）
- filters: 提取过滤条件

返回格式要求：
```json
{
    "intent": "query|attribution|report",
    "metrics": ["销售额"],
    "dimensions": ["区域"],
    "time_range": "2024-01",
    "filters": {},
    "confidence": 0.95
}
```"""


@tool
def recognize_intent(question: str) -> dict:
    """
    识别用户问题的意图类型
    
    Args:
        question: 用户输入的自然语言问题
    
    Returns:
        意图识别结果，包含意图类型、指标、维度、时间范围等信息
    """
    try:
        # 使用结构化输出
        structured_llm = llm_service.with_structured_output(IntentResult)
        
        prompt = f"请分析以下用户问题的意图：\n\n{question}"
        result = structured_llm.invoke(prompt)
        
        return result.model_dump()
        
    except Exception as e:
        # 如果结构化输出失败，使用普通调用并手动解析
        try:
            response = llm_service.invoke(
                question,
                system_prompt=INTENT_SYSTEM_PROMPT
            )
            
            # 尝试解析 JSON
            import json
            import re
            
            # 提取 JSON 部分
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                data = json.loads(json_match.group())
                return {
                    "intent": data.get("intent", "unknown"),
                    "metrics": data.get("metrics", []),
                    "dimensions": data.get("dimensions", []),
                    "time_range": data.get("time_range"),
                    "filters": data.get("filters", {}),
                    "confidence": data.get("confidence", 0.5)
                }
        except Exception:
            pass
        
        # 返回默认结果
        return {
            "intent": "unknown",
            "metrics": [],
            "dimensions": [],
            "time_range": None,
            "filters": {},
            "confidence": 0.0,
            "error": str(e)
        }


def recognize_intent_sync(question: str) -> IntentResult:
    """
    同步版本的意图识别，返回结构化对象
    
    Args:
        question: 用户问题
    
    Returns:
        IntentResult 对象
    """
    result_dict = recognize_intent.invoke({"question": question})
    return IntentResult(**result_dict)
