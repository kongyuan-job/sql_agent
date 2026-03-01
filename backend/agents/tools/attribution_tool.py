"""
数据归因分析工具
分析数据变化的原因
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from langchain_core.tools import tool

from database.db_setup import execute_query
from services.llm_service import llm_service


class AttributionResult(BaseModel):
    """归因分析结果"""
    success: bool = Field(description="是否成功")
    summary: str = Field(default="", description="分析摘要")
    factors: List[Dict[str, Any]] = Field(default_factory=list, description="影响因素列表")
    details: str = Field(default="", description="详细分析")
    error: Optional[str] = Field(default=None, description="错误信息")


# 归因分析系统提示词
ATTRIBUTION_SYSTEM_PROMPT = """你是一个数据分析专家，专注于数据归因分析。你的任务是根据提供的数据，分析数据变化的原因。

分析方法：
1. 同比分析：与去年同期对比
2. 环比分析：与上一周期对比
3. 维度拆解：按不同维度（区域、产品、用户等）分解变化
4. 贡献度分析：计算各因素对总体变化的贡献比例

分析框架：
1. 描述变化：明确数据变化的幅度和方向
2. 识别因素：找出可能影响变化的因素
3. 量化影响：计算各因素的贡献度
4. 形成结论：给出主要结论和建议

请基于提供的数据进行分析，返回结构化的分析结果。
分析要客观、有数据支撑，避免主观臆断。
使用中文输出结果。"""


def get_comparison_data(metric: str, time_range: str, dimensions: List[str] = None) -> Dict[str, Any]:
    """
    获取对比分析数据
    
    Args:
        metric: 指标名称
        time_range: 时间范围
        dimensions: 分析维度
    
    Returns:
        对比数据
    """
    # 解析时间范围
    year, month = None, None
    if time_range:
        parts = time_range.split('-')
        if len(parts) >= 1:
            year = parts[0]
        if len(parts) >= 2:
            month = parts[1]
    
    data = {}
    
    try:
        # 当前周期数据
        if year and month:
            # 当月数据
            current_sql = f"""
                SELECT 
                    region,
                    SUM(amount) as total_amount,
                    COUNT(*) as order_count,
                    SUM(quantity) as total_quantity
                FROM sales 
                WHERE strftime('%Y', date) = '{year}' 
                AND strftime('%m', date) = '{month}'
                GROUP BY region
            """
            data['current'] = execute_query(current_sql)
            
            # 上月数据（环比）
            prev_month = int(month) - 1
            prev_year = year
            if prev_month == 0:
                prev_month = 12
                prev_year = str(int(year) - 1)
            prev_month_str = f"{prev_month:02d}"
            
            prev_sql = f"""
                SELECT 
                    region,
                    SUM(amount) as total_amount,
                    COUNT(*) as order_count,
                    SUM(quantity) as total_quantity
                FROM sales 
                WHERE strftime('%Y', date) = '{prev_year}' 
                AND strftime('%m', date) = '{prev_month_str}'
                GROUP BY region
            """
            data['previous'] = execute_query(prev_sql)
            
            # 去年同期数据（同比）
            yoy_year = str(int(year) - 1)
            yoy_sql = f"""
                SELECT 
                    region,
                    SUM(amount) as total_amount,
                    COUNT(*) as order_count,
                    SUM(quantity) as total_quantity
                FROM sales 
                WHERE strftime('%Y', date) = '{yoy_year}' 
                AND strftime('%m', date) = '{month}'
                GROUP BY region
            """
            data['yoy'] = execute_query(yoy_sql)
            
        elif year:
            # 全年数据
            current_sql = f"""
                SELECT 
                    region,
                    strftime('%m', date) as month,
                    SUM(amount) as total_amount,
                    COUNT(*) as order_count
                FROM sales 
                WHERE strftime('%Y', date) = '{year}'
                GROUP BY region, month
                ORDER BY month
            """
            data['current'] = execute_query(current_sql)
            
            # 去年数据
            prev_year = str(int(year) - 1)
            prev_sql = f"""
                SELECT 
                    region,
                    strftime('%m', date) as month,
                    SUM(amount) as total_amount,
                    COUNT(*) as order_count
                FROM sales 
                WHERE strftime('%Y', date) = '{prev_year}'
                GROUP BY region, month
                ORDER BY month
            """
            data['yoy'] = execute_query(prev_sql)
        
        # 按产品类别分析
        if year and month:
            category_sql = f"""
                SELECT 
                    p.category,
                    SUM(s.amount) as total_amount,
                    SUM(s.quantity) as total_quantity
                FROM sales s
                JOIN products p ON s.product_id = p.product_id
                WHERE strftime('%Y', s.date) = '{year}' 
                AND strftime('%m', s.date) = '{month}'
                GROUP BY p.category
                ORDER BY total_amount DESC
            """
            data['by_category'] = execute_query(category_sql)
            
        # 按用户等级分析
        if year and month:
            user_level_sql = f"""
                SELECT 
                    u.level,
                    COUNT(DISTINCT s.user_id) as user_count,
                    SUM(s.amount) as total_amount
                FROM sales s
                JOIN users u ON s.user_id = u.user_id
                WHERE strftime('%Y', s.date) = '{year}' 
                AND strftime('%m', s.date) = '{month}'
                GROUP BY u.level
                ORDER BY total_amount DESC
            """
            data['by_user_level'] = execute_query(user_level_sql)
            
    except Exception as e:
        data['error'] = str(e)
    
    return data


@tool
def analyze_attribution(question: str, time_range: str = None) -> dict:
    """
    执行数据归因分析，找出数据变化的原因
    
    Args:
        question: 用户的分析问题
        time_range: 时间范围（可选）
    
    Returns:
        归因分析结果
    """
    try:
        # 解析问题，提取关键信息
        extraction_prompt = f"""分析以下问题，提取关键信息：
问题：{question}

请返回 JSON 格式：
{{
    "metric": "关注的指标（如销售额、用户数等）",
    "time_range": "时间范围（如 2024-02）",
    "change_direction": "变化方向（上升/下降）",
    "analysis_type": "分析类型（环比/同比）"
}}"""
        
        extraction_result = llm_service.invoke(extraction_prompt)
        
        # 获取对比数据
        import json
        import re
        
        try:
            json_match = re.search(r'\{[\s\S]*\}', extraction_result)
            if json_match:
                params = json.loads(json_match.group())
            else:
                params = {}
        except Exception:
            params = {}
        
        # 使用提取的时间范围或传入的时间范围
        actual_time_range = time_range or params.get('time_range')
        
        # 获取分析数据
        comparison_data = get_comparison_data(
            metric=params.get('metric', '销售额'),
            time_range=actual_time_range,
            dimensions=['region', 'category']
        )
        
        # 构建分析提示
        analysis_prompt = f"""请分析以下数据，回答问题：{question}

数据信息：
{json.dumps(comparison_data, ensure_ascii=False, indent=2)}

请按照以下格式返回分析结果：
{{
    "summary": "一句话总结主要发现",
    "factors": [
        {{
            "name": "因素名称",
            "impact": "影响程度（百分比）",
            "description": "详细说明"
        }}
    ],
    "details": "详细的分析过程和结论"
}}"""
        
        analysis_result = llm_service.invoke(
            analysis_prompt,
            system_prompt=ATTRIBUTION_SYSTEM_PROMPT
        )
        
        # 解析分析结果
        try:
            json_match = re.search(r'\{[\s\S]*\}', analysis_result)
            if json_match:
                result_data = json.loads(json_match.group())
            else:
                result_data = {
                    "summary": analysis_result,
                    "factors": [],
                    "details": analysis_result
                }
        except Exception:
            result_data = {
                "summary": analysis_result[:200] if len(analysis_result) > 200 else analysis_result,
                "factors": [],
                "details": analysis_result
            }
        
        return AttributionResult(
            success=True,
            summary=result_data.get('summary', ''),
            factors=result_data.get('factors', []),
            details=result_data.get('details', '')
        ).model_dump()
        
    except Exception as e:
        return AttributionResult(
            success=False,
            error=f"归因分析失败: {str(e)}"
        ).model_dump()


def format_attribution_report(result: AttributionResult) -> str:
    """
    格式化归因分析报告
    
    Args:
        result: 归因分析结果
    
    Returns:
        格式化的报告文本
    """
    if not result.success:
        return f"分析失败: {result.error}"
    
    report = f"## 归因分析摘要\n\n{result.summary}\n\n"
    
    if result.factors:
        report += "### 影响因素\n\n"
        for i, factor in enumerate(result.factors, 1):
            report += f"{i}. **{factor.get('name', '未知因素')}**\n"
            report += f"   - 影响程度: {factor.get('impact', '未知')}\n"
            report += f"   - 说明: {factor.get('description', '')}\n\n"
    
    if result.details:
        report += f"### 详细分析\n\n{result.details}\n"
    
    return report
