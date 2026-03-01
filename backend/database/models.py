"""
数据库表结构定义
"""
from dataclasses import dataclass
from typing import Optional
from datetime import datetime


@dataclass
class User:
    """用户表"""
    user_id: int
    name: str
    region: str  # 华东、华南、华北、华中、西南、西北
    register_date: str  # YYYY-MM-DD
    level: str  # 普通会员、银卡会员、金卡会员、钻石会员


@dataclass
class Product:
    """产品表"""
    product_id: int
    name: str
    category: str  # 电子产品、服装、食品、家居、美妆
    price: float


@dataclass
class Sale:
    """销售表"""
    sale_id: int
    date: str  # YYYY-MM-DD
    user_id: int
    product_id: int
    region: str
    quantity: int
    amount: float  # 销售金额


@dataclass
class Inventory:
    """库存表"""
    inventory_id: int
    product_id: int
    date: str  # YYYY-MM-DD
    stock_quantity: int
    warehouse_region: str  # 仓库所在区域


# 表结构 SQL 定义
TABLE_SCHEMAS = {
    "users": """
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        region TEXT NOT NULL,
        register_date TEXT NOT NULL,
        level TEXT NOT NULL
    )
    """,
    "products": """
    CREATE TABLE IF NOT EXISTS products (
        product_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL
    )
    """,
    "sales": """
    CREATE TABLE IF NOT EXISTS sales (
        sale_id INTEGER PRIMARY KEY,
        date TEXT NOT NULL,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        region TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        amount REAL NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(user_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    )
    """,
    "inventory": """
    CREATE TABLE IF NOT EXISTS inventory (
        inventory_id INTEGER PRIMARY KEY,
        product_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        stock_quantity INTEGER NOT NULL,
        warehouse_region TEXT NOT NULL,
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    )
    """
}


def create_tables(conn) -> None:
    """创建所有表"""
    cursor = conn.cursor()
    for table_name, schema in TABLE_SCHEMAS.items():
        cursor.execute(schema)
    conn.commit()


def get_schema_description() -> str:
    """获取数据库表结构描述，用于 LLM 上下文"""
    return """
数据库表结构说明：

1. users（用户表）
   - user_id: 用户ID（主键）
   - name: 用户姓名
   - region: 所属区域（华东、华南、华北、华中、西南、西北）
   - register_date: 注册日期
   - level: 会员等级（普通会员、银卡会员、金卡会员、钻石会员）

2. products（产品表）
   - product_id: 产品ID（主键）
   - name: 产品名称
   - category: 产品类别（电子产品、服装、食品、家居、美妆）
   - price: 产品单价

3. sales（销售表）
   - sale_id: 销售记录ID（主键）
   - date: 销售日期
   - user_id: 用户ID（外键）
   - product_id: 产品ID（外键）
   - region: 销售区域
   - quantity: 销售数量
   - amount: 销售金额

4. inventory（库存表）
   - inventory_id: 库存记录ID（主键）
   - product_id: 产品ID（外键）
   - date: 库存日期
   - stock_quantity: 库存数量
   - warehouse_region: 仓库所在区域

常用分析维度：
- 时间维度：按年、月、日分析
- 区域维度：按不同区域对比分析
- 产品维度：按产品类别分析
- 用户维度：按会员等级分析
"""
