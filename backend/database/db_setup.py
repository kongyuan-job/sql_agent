"""
数据库初始化模块
"""
import sqlite3
from pathlib import Path
from typing import Optional

from .models import create_tables


def get_db_path() -> Path:
    """获取数据库文件路径"""
    from config import settings, DATA_DIR
    db_path = Path(settings.database_path)
    if not db_path.is_absolute():
        db_path = DATA_DIR / db_path.name
    return db_path


def init_database(drop_existing: bool = False) -> Path:
    """
    初始化数据库
    
    Args:
        drop_existing: 是否删除已存在的数据库
    
    Returns:
        数据库文件路径
    """
    db_path = get_db_path()
    
    # 确保目录存在
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 如果需要删除已存在的数据库
    if drop_existing and db_path.exists():
        db_path.unlink()
    
    # 创建数据库连接
    conn = sqlite3.connect(str(db_path))
    
    try:
        # 创建表结构
        create_tables(conn)
        print(f"数据库初始化完成: {db_path}")
    finally:
        conn.close()
    
    return db_path


def get_connection() -> sqlite3.Connection:
    """获取数据库连接"""
    db_path = get_db_path()
    conn = sqlite3.connect(str(db_path))
    # 启用外键约束
    conn.execute("PRAGMA foreign_keys = ON")
    # 返回字典格式的结果
    conn.row_factory = sqlite3.Row
    return conn


def execute_query(sql: str, params: tuple = ()) -> list[dict]:
    """
    执行 SQL 查询并返回结果
    
    Args:
        sql: SQL 查询语句
        params: 查询参数
    
    Returns:
        查询结果列表
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        columns = [description[0] for description in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return results
    finally:
        conn.close()


def execute_update(sql: str, params: tuple = ()) -> int:
    """
    执行 SQL 更新操作
    
    Args:
        sql: SQL 更新语句
        params: 更新参数
    
    Returns:
        影响的行数
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def validate_sql(sql: str) -> tuple[bool, str]:
    """
    校验 SQL 语句
    
    Args:
        sql: SQL 语句
    
    Returns:
        (是否有效, 错误信息)
    """
    sql_upper = sql.strip().upper()
    
    # 只允许 SELECT 语句
    if not sql_upper.startswith("SELECT"):
        return False, "只允许执行 SELECT 查询语句"
    
    # 禁止危险操作
    forbidden_keywords = ["DROP", "DELETE", "TRUNCATE", "ALTER", "CREATE", "INSERT", "UPDATE", "GRANT", "REVOKE"]
    for keyword in forbidden_keywords:
        if keyword in sql_upper:
            return False, f"禁止使用 {keyword} 操作"
    
    # 尝试解析 SQL 语法
    try:
        conn = get_connection()
        cursor = conn.cursor()
        # 使用 EXPLAIN 验证语法
        cursor.execute(f"EXPLAIN {sql}")
        conn.close()
        return True, ""
    except sqlite3.Error as e:
        return False, f"SQL 语法错误: {str(e)}"


if __name__ == "__main__":
    # 初始化数据库
    init_database(drop_existing=True)
