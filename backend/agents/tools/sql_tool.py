"""
SQL 查询工具
根据自然语言生成 SQL 并执行查询
"""
import json
import re
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from langchain_core.tools import tool

from database.db_setup import execute_query, validate_sql
from database.models import get_schema_description
from services.llm_service import llm_service


class SQLResult(BaseModel):
    """SQL 执行结果"""
    success: bool = Field(description="是否成功")
    sql: str = Field(default="", description="生成的 SQL 语句")
    data: List[Dict[str, Any]] = Field(default_factory=list, description="查询结果")
    error: Optional[str] = Field(default=None, description="错误信息")
    row_count: int = Field(default=0, description="结果行数")


# SQL 生成系统提示词
SQL_SYSTEM_PROMPT = f"""你是一个 SQL 查询专家。根据用户的问题和数据库表结构，生成正确的 SQLite SQL 查询语句。

{get_schema_description()}

重要规则：
1. 只能生成 SELECT 查询语句，不能使用 INSERT、UPDATE、DELETE、DROP 等修改操作
2. 使用标准 SQLite 语法
3. 对于日期查询，使用 strftime 函数进行格式化
   - 按年查询：strftime('%Y', date) = '2024'
   - 按月查询：strftime('%Y-%m', date) = '2024-01'
   - 按季度查询：可以用 (strftime('%m', date) BETWEEN '01' AND '03') 等
4. 对于聚合查询，使用 SUM、COUNT、AVG、MAX、MIN 等函数
5. 对于分组查询，使用 GROUP BY 和 ORDER BY
6. 字段名和表名使用正确的大小写
7. 给结果字段起有意义的别名，使用 AS 关键字
8. 涉及多表查询时，正确使用 JOIN

示例：
Q: 2024年1月销售额是多少？
A: SELECT SUM(amount) as total_sales FROM sales WHERE strftime('%Y-%m', date) = '2024-01'

Q: 各区域销售额对比
A: SELECT region, SUM(amount) as total_sales FROM sales GROUP BY region ORDER BY total_sales DESC

Q: 每月销售趋势
A: SELECT strftime('%Y-%m', date) as month, SUM(amount) as total_sales FROM sales GROUP BY month ORDER BY month

请只返回 SQL 语句，不要包含任何解释或 markdown 格式。"""


@tool(return_direct=True)
def execute_sql_query(question: str) -> dict:
    """
    根据自然语言问题生成 SQL 并执行查询
    
    Args:
        question: 用户的自然语言问题
    
    Returns:
        包含 SQL 语句和查询结果的字典
    """
    try:
        # 生成 SQL
        sql_response = llm_service.invoke(
            question,
            system_prompt=SQL_SYSTEM_PROMPT
        )
        
        # 清理 SQL 语句
        sql = _clean_sql(sql_response)
        
        if not sql:
            return SQLResult(
                success=False,
                error="无法生成有效的 SQL 语句"
            ).model_dump()
        
        # 校验 SQL
        is_valid, error_msg = validate_sql(sql)
        if not is_valid:
            return SQLResult(
                success=False,
                sql=sql,
                error=error_msg
            ).model_dump()
        
        # 执行查询
        results = execute_query(sql)
        
        return SQLResult(
            success=True,
            sql=sql,
            data=results,
            row_count=len(results)
        ).model_dump()
        
    except Exception as e:
        return SQLResult(
            success=False,
            error=f"查询执行错误: {str(e)}"
        ).model_dump()


def _clean_sql(sql_response: str) -> str:
    """
    清理 SQL 响应，提取纯净的 SQL 语句
    
    Args:
        sql_response: LLM 返回的原始响应
    
    Returns:
        清理后的 SQL 语句
    """
    # 移除 markdown 代码块标记
    sql = re.sub(r'^```sql\s*', '', sql_response, flags=re.IGNORECASE)
    sql = re.sub(r'^```\s*', '', sql)
    sql = re.sub(r'\s*```$', '', sql)
    
    # 移除多余空白
    sql = sql.strip()
    
    # 确保以 SELECT 开头
    if not sql.upper().startswith('SELECT'):
        # 尝试提取 SELECT 语句
        select_match = re.search(r'SELECT[\s\S]+', sql, re.IGNORECASE)
        if select_match:
            sql = select_match.group(0)
        else:
            return ""
    
    # 移除末尾分号
    sql = sql.rstrip(';')
    
    return sql


def generate_sql(question: str) -> str:
    """
    仅生成 SQL 语句，不执行
    
    Args:
        question: 用户问题
    
    Returns:
        生成的 SQL 语句
    """
    sql_response = llm_service.invoke(
        question,
        system_prompt=SQL_SYSTEM_PROMPT
    )
    return _clean_sql(sql_response)


def execute_sql_sync(sql: str) -> SQLResult:
    """
    直接执行 SQL 语句
    
    Args:
        sql: SQL 语句
    
    Returns:
        SQLResult 对象
    """
    try:
        # 校验 SQL
        is_valid, error_msg = validate_sql(sql)
        if not is_valid:
            return SQLResult(
                success=False,
                sql=sql,
                error=error_msg
            )
        
        # 执行查询
        results = execute_query(sql)
        
        return SQLResult(
            success=True,
            sql=sql,
            data=results,
            row_count=len(results)
        )
        
    except Exception as e:
        return SQLResult(
            success=False,
            sql=sql,
            error=str(e)
        )
