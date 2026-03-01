"""
报告生成工具
生成结构化数据分析报告
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from datetime import datetime
import json

from database.db_setup import execute_query
from services.llm_service import llm_service


class ReportResult(BaseModel):
    """报告生成结果"""
    success: bool = Field(description="是否成功")
    title: str = Field(default="", description="报告标题")
    content: str = Field(default="", description="报告内容（HTML格式）")
    sections: List[Dict[str, Any]] = Field(default_factory=list, description="报告章节")
    generated_at: str = Field(default="", description="生成时间")
    error: Optional[str] = Field(default=None, description="错误信息")


# 报告生成系统提示词
REPORT_SYSTEM_PROMPT = """你是一个数据分析报告撰写专家。根据提供的数据，生成结构清晰、内容丰富的数据分析报告。

报告结构要求：
1. 概述：简要说明报告目的和数据范围
2. 关键发现：列出最重要的3-5个发现
3. 详细分析：按维度深入分析
4. 趋势分析：展示数据变化趋势
5. 结论与建议：总结并给出建议

报告格式要求：
- 直接生成 HTML 格式，不要使用 Markdown
- 使用语义化 HTML 标签（section, article, h1-h4, p, ul, ol, li, table, tr, td, th 等）
- 使用中文
- 数据准确，有数据支撑
- 可以使用内联 CSS 样式美化报告
- 关键数据使用 <strong> 或 <span class="highlight"> 高亮
- 表格数据使用 <table> 标签

请确保报告专业、易读，适合非技术用户阅读。

HTML 模板示例：
<section class="report-section">
  <h2>章节标题</h2>
  <p>段落内容，<strong>关键数据</strong> 需要高亮。</p>
  <table class="data-table">
    <tr><th>列1</th><th>列2</th></tr>
    <tr><td>值1</td><td>值2</td></tr>
  </table>
</section>
"""


def get_report_data(time_range: str = None, dimensions: List[str] = None) -> Dict[str, Any]:
    """
    获取报告所需的统计数据
    
    Args:
        time_range: 时间范围
        dimensions: 分析维度
    
    Returns:
        统计数据
    """
    data = {}
    
    # 解析时间范围
    year, month, quarter = None, None, None
    if time_range:
        parts = time_range.split('-')
        if len(parts) >= 1:
            year = parts[0]
        if len(parts) >= 2:
            if parts[1].startswith('Q'):
                quarter = parts[1]
            else:
                month = parts[1]
    
    try:
        # 基础统计
        base_where = ""
        if year:
            base_where = f"WHERE strftime('%Y', date) = '{year}'"
            if month:
                base_where += f" AND strftime('%m', date) = '{month}'"
            elif quarter:
                q_months = {
                    'Q1': ('01', '03'),
                    'Q2': ('04', '06'),
                    'Q3': ('07', '09'),
                    'Q4': ('10', '12')
                }
                if quarter in q_months:
                    start, end = q_months[quarter]
                    base_where += f" AND strftime('%m', date) BETWEEN '{start}' AND '{end}'"
        
        # 总体销售统计
        overall_sql = f"""
            SELECT 
                COUNT(*) as total_orders,
                SUM(amount) as total_revenue,
                AVG(amount) as avg_order_value,
                SUM(quantity) as total_quantity,
                COUNT(DISTINCT user_id) as unique_customers
            FROM sales 
            {base_where}
        """
        data['overall'] = execute_query(overall_sql)
        
        # 按区域统计
        region_sql = f"""
            SELECT 
                region,
                COUNT(*) as order_count,
                SUM(amount) as revenue,
                AVG(amount) as avg_order_value
            FROM sales 
            {base_where}
            GROUP BY region
            ORDER BY revenue DESC
        """
        data['by_region'] = execute_query(region_sql)
        
        # 按产品类别统计
        category_sql = f"""
            SELECT 
                p.category,
                COUNT(*) as order_count,
                SUM(s.amount) as revenue,
                SUM(s.quantity) as quantity
            FROM sales s
            JOIN products p ON s.product_id = p.product_id
            {base_where.replace('FROM sales', 'FROM sales s')}
            {'AND' if base_where else 'WHERE'} 1=1
            GROUP BY p.category
            ORDER BY revenue DESC
        """
        data['by_category'] = execute_query(category_sql)
        
        # 月度趋势（如果有年份）
        if year and not month:
            trend_sql = f"""
                SELECT 
                    strftime('%m', date) as month,
                    COUNT(*) as order_count,
                    SUM(amount) as revenue
                FROM sales 
                WHERE strftime('%Y', date) = '{year}'
                GROUP BY month
                ORDER BY month
            """
            data['monthly_trend'] = execute_query(trend_sql)
        
        # 用户分析
        user_sql = f"""
            SELECT 
                u.level,
                COUNT(DISTINCT s.user_id) as user_count,
                SUM(s.amount) as total_spending,
                AVG(s.amount) as avg_spending
            FROM sales s
            JOIN users u ON s.user_id = u.user_id
            {base_where.replace('date', 's.date')}
            GROUP BY u.level
            ORDER BY total_spending DESC
        """
        data['by_user_level'] = execute_query(user_sql)
        
        # Top 产品
        top_products_sql = f"""
            SELECT 
                p.name as product_name,
                p.category,
                SUM(s.quantity) as total_quantity,
                SUM(s.amount) as total_revenue
            FROM sales s
            JOIN products p ON s.product_id = p.product_id
            {base_where.replace('date', 's.date')}
            {'AND' if base_where else 'WHERE'} 1=1
            GROUP BY p.product_id
            ORDER BY total_revenue DESC
            LIMIT 10
        """
        data['top_products'] = execute_query(top_products_sql)
        
        # 同比对比（如果指定了年份）
        if year:
            prev_year = str(int(year) - 1)
            prev_where = base_where.replace(year, prev_year)
            
            prev_overall_sql = f"""
                SELECT 
                    COUNT(*) as total_orders,
                    SUM(amount) as total_revenue,
                    AVG(amount) as avg_order_value
                FROM sales 
                {prev_where}
            """
            data['yoy_comparison'] = {
                'current': data['overall'],
                'previous': execute_query(prev_overall_sql)
            }
        
    except Exception as e:
        data['error'] = str(e)
    
    return data


@tool
def generate_report(question: str, time_range: str = None, report_type: str = "general") -> dict:
    """
    生成数据分析报告
    
    Args:
        question: 用户问题或报告需求描述
        time_range: 时间范围（可选，如 2024、2024-Q1、2024-01）
        report_type: 报告类型（general/monthly/quarterly/annual）
    
    Returns:
        报告生成结果
    """
    try:
        # 提取时间范围
        extraction_prompt = f"""分析以下报告需求，提取关键信息：
需求：{question}

请返回 JSON 格式：
{{
    "time_range": "时间范围（如 2024、2024-Q1、2024-01）",
    "report_type": "报告类型（sales/user/operation/general）",
    "focus_areas": ["关注领域1", "关注领域2"]
}}"""
        
        extraction_result = llm_service.invoke(extraction_prompt)
        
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
        actual_time_range = time_range or params.get('time_range', '2024')
        actual_report_type = report_type if report_type != "general" else params.get('report_type', 'general')
        
        # 获取报告数据
        report_data = get_report_data(actual_time_range)
        
        # 生成报告标题
        time_desc = actual_time_range
        if 'Q' in actual_time_range:
            time_desc = f"{actual_time_range.split('-')[0]}年{actual_time_range.split('-')[1]}"
        elif '-' in actual_time_range:
            parts = actual_time_range.split('-')
            if len(parts) == 2 and len(parts[1]) == 2:
                time_desc = f"{parts[0]}年{parts[1]}月"
            else:
                time_desc = f"{actual_time_range}年"
        else:
            time_desc = f"{actual_time_range}年"
        
        title = f"{time_desc}数据分析报告"
        
        # 构建报告生成提示
        report_prompt = f"""请根据以下数据生成一份专业的数据分析报告，直接输出 HTML 格式。

报告标题：{title}
报告需求：{question}

数据信息：
{json.dumps(report_data, ensure_ascii=False, indent=2)}

请直接输出完整的 HTML 内容（不要包含 ```html 代码块标记），包含：
1. 报告概述
2. 关键发现（使用卡片或列表样式）
3. 详细分析（区域、产品、用户等维度，使用表格展示数据）
4. 数据趋势
5. 结论与建议

样式要求：
- 使用内联 CSS 样式
- 主色调使用 #5B8FF9
- 表格使用斑马纹样式
- 关键数字使用大字体高亮
- 整体风格现代简洁"""

        report_content = llm_service.invoke(
            report_prompt,
            system_prompt=REPORT_SYSTEM_PROMPT
        )
        
        # 清理可能包含的代码块标记
        import re
        report_content = re.sub(r'^```html\s*', '', report_content, flags=re.IGNORECASE)
        report_content = re.sub(r'^```\s*', '', report_content)
        report_content = re.sub(r'\s*```$', '', report_content)
        report_content = report_content.strip()
        
        # 添加基础样式包装
        styled_report = f"""
<style>
.report-container {{
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  line-height: 1.6;
  color: #333;
  max-width: 100%;
}}
.report-container h1 {{
  font-size: 1.75rem;
  color: #1a1a1a;
  border-bottom: 3px solid #5B8FF9;
  padding-bottom: 12px;
  margin-bottom: 24px;
}}
.report-container h2 {{
  font-size: 1.25rem;
  color: #5B8FF9;
  margin: 24px 0 16px;
  padding-left: 12px;
  border-left: 4px solid #5B8FF9;
}}
.report-container h3 {{
  font-size: 1.1rem;
  color: #333;
  margin: 20px 0 12px;
}}
.report-container p {{
  margin-bottom: 12px;
}}
.report-container .highlight {{
  background: linear-gradient(135deg, #5B8FF9 0%, #61DDAA 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  font-weight: bold;
}}
.report-container strong {{
  color: #5B8FF9;
  font-weight: 600;
}}
.report-container .data-table {{
  width: 100%;
  border-collapse: collapse;
  margin: 16px 0;
  font-size: 0.9rem;
}}
.report-container .data-table th {{
  background: linear-gradient(135deg, #5B8FF9, #61DDAA);
  color: white;
  padding: 12px;
  text-align: left;
}}
.report-container .data-table td {{
  padding: 10px 12px;
  border-bottom: 1px solid #eee;
}}
.report-container .data-table tr:nth-child(even) {{
  background: #f8f9fa;
}}
.report-container .data-table tr:hover {{
  background: #e8f4fd;
}}
.report-container .metric-card {{
  display: inline-block;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 16px 24px;
  border-radius: 12px;
  margin: 8px;
  text-align: center;
}}
.report-container .metric-card .value {{
  font-size: 1.5rem;
  font-weight: bold;
}}
.report-container .metric-card .label {{
  font-size: 0.85rem;
  opacity: 0.9;
}}
.report-container .key-finding {{
  background: #f0f7ff;
  border-left: 4px solid #5B8FF9;
  padding: 12px 16px;
  margin: 12px 0;
  border-radius: 0 8px 8px 0;
}}
.report-container ul, .report-container ol {{
  margin: 12px 0;
  padding-left: 24px;
}}
.report-container li {{
  margin-bottom: 8px;
}}
.report-container .report-section {{
  margin-bottom: 24px;
}}
</style>
<div class="report-container">
{report_content}
</div>
"""
        
        # 解析报告章节
        sections = []
        current_section = None
        for line in report_content.split('\n'):
            if line.startswith('## '):
                if current_section:
                    sections.append(current_section)
                current_section = {'title': line[3:], 'content': ''}
            elif current_section:
                current_section['content'] += line + '\n'
        if current_section:
            sections.append(current_section)
        
        return ReportResult(
            success=True,
            title=title,
            content=report_content,
            sections=sections,
            generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ).model_dump()
        
    except Exception as e:
        return ReportResult(
            success=False,
            error=f"报告生成失败: {str(e)}"
        ).model_dump()


def get_report_types() -> List[Dict[str, str]]:
    """
    获取支持的报告类型列表
    
    Returns:
        报告类型列表
    """
    return [
        {"type": "general", "name": "综合报告", "description": "全面的业务数据分析报告"},
        {"type": "sales", "name": "销售报告", "description": "销售业绩分析报告"},
        {"type": "user", "name": "用户报告", "description": "用户行为分析报告"},
        {"type": "operation", "name": "运营报告", "description": "运营数据分析报告"},
    ]
