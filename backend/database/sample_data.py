"""
示例数据生成模块
生成 2023-2024 年的业务模拟数据
"""
import random
from datetime import datetime, timedelta
from typing import List, Tuple
import sqlite3

from database.db_setup import get_db_path


# 基础数据配置
REGIONS = ["华东", "华南", "华北", "华中", "西南", "西北"]
USER_LEVELS = ["普通会员", "银卡会员", "金卡会员", "钻石会员"]
CATEGORIES = ["电子产品", "服装", "食品", "家居", "美妆"]
WAREHOUSE_REGIONS = ["华东仓", "华南仓", "华北仓", "华中仓", "西南仓", "西北仓"]

# 产品配置
PRODUCTS = [
    # 电子产品
    ("智能手机X1", "电子产品", 3999),
    ("笔记本电脑Pro", "电子产品", 6999),
    ("无线耳机Air", "电子产品", 299),
    ("智能手表S3", "电子产品", 1299),
    ("平板电脑Mini", "电子产品", 2499),
    # 服装
    ("男士羽绒服", "服装", 599),
    ("女士连衣裙", "服装", 399),
    ("运动鞋Pro", "服装", 499),
    ("儿童套装", "服装", 199),
    ("休闲T恤", "服装", 99),
    # 食品
    ("进口零食礼包", "食品", 128),
    ("有机坚果组合", "食品", 88),
    ("精品咖啡豆", "食品", 168),
    ("健康燕麦片", "食品", 58),
    ("进口红酒", "食品", 298),
    # 家居
    ("智能台灯", "家居", 199),
    ("记忆枕头", "家居", 299),
    ("香薰套装", "家居", 89),
    ("床上四件套", "家居", 399),
    ("收纳整理盒", "家居", 49),
    # 美妆
    ("护肤套装", "美妆", 599),
    ("精华液", "美妆", 399),
    ("面膜套装", "美妆", 129),
    ("口红礼盒", "美妆", 299),
    ("香水", "美妆", 459),
]

# 用户名字库
FIRST_NAMES = ["张", "李", "王", "刘", "陈", "杨", "赵", "黄", "周", "吴", "徐", "孙", "马", "朱", "胡"]
LAST_NAMES = ["伟", "芳", "娜", "秀英", "敏", "静", "丽", "强", "磊", "军", "洋", "勇", "艳", "杰", "娟", "涛", "明", "超", "秀兰", "霞"]


def generate_random_date(start_date: datetime, end_date: datetime) -> str:
    """生成随机日期"""
    delta = end_date - start_date
    random_days = random.randint(0, delta.days)
    date = start_date + timedelta(days=random_days)
    return date.strftime("%Y-%m-%d")


def generate_users(count: int = 500) -> List[Tuple]:
    """生成用户数据"""
    users = []
    start_date = datetime(2022, 1, 1)
    end_date = datetime(2024, 12, 31)
    
    for i in range(1, count + 1):
        name = random.choice(FIRST_NAMES) + random.choice(LAST_NAMES)
        region = random.choice(REGIONS)
        register_date = generate_random_date(start_date, end_date)
        # 会员等级按概率分布
        level = random.choices(
            USER_LEVELS, 
            weights=[50, 30, 15, 5],  # 普通会员最多
            k=1
        )[0]
        users.append((i, name, region, register_date, level))
    
    return users


def generate_products() -> List[Tuple]:
    """生成产品数据"""
    return [(i + 1, name, category, price) for i, (name, category, price) in enumerate(PRODUCTS)]


def generate_sales(start_id: int, users: List[Tuple], products: List[Tuple], 
                   start_date: datetime, end_date: datetime, count: int = 5000) -> List[Tuple]:
    """
    生成销售数据
    
    增加一些数据特征以便于分析：
    - 11月、12月销售额较高（双十一、双十二）
    - 2月销售额较低（春节）
    - 华东、华南区域销售较好
    - 周末销售量较高
    """
    sales = []
    sale_id = start_id
    
    # 区域销售权重
    region_weights = {
        "华东": 25, "华南": 22, "华北": 18, 
        "华中": 15, "西南": 12, "西北": 8
    }
    
    for _ in range(count):
        # 随机日期，但考虑月份权重
        month_weights = [8, 7, 6, 8, 9, 10, 11, 10, 11, 12, 15, 18]  # 11-12月权重高
        month = random.choices(range(1, 13), weights=month_weights, k=1)[0]
        year = random.choice([2023, 2024])
        day = random.randint(1, 28)
        
        try:
            date = datetime(year, month, day)
        except ValueError:
            date = datetime(year, month, 1)
        
        date_str = date.strftime("%Y-%m-%d")
        
        # 随机用户
        user = random.choice(users)
        user_id = user[0]
        
        # 随机产品
        product = random.choice(products)
        product_id = product[0]
        product_price = product[3]
        
        # 区域（按权重选择）
        region = random.choices(
            list(region_weights.keys()), 
            weights=list(region_weights.values()), 
            k=1
        )[0]
        
        # 数量（1-5件，周末倾向于更多）
        if date.weekday() >= 5:  # 周末
            quantity = random.randint(2, 6)
        else:
            quantity = random.randint(1, 4)
        
        # 金额（加入随机折扣）
        discount = random.uniform(0.85, 1.0)
        amount = round(product_price * quantity * discount, 2)
        
        sales.append((sale_id, date_str, user_id, product_id, region, quantity, amount))
        sale_id += 1
    
    return sales


def generate_inventory(products: List[Tuple], start_date: datetime, 
                       end_date: datetime) -> List[Tuple]:
    """生成库存数据"""
    inventory = []
    inventory_id = 1
    
    current_date = start_date
    while current_date <= end_date:
        for product in products:
            product_id = product[0]
            
            # 每个产品在每个仓库都有库存记录
            for warehouse in WAREHOUSE_REGIONS:
                # 库存数量随机波动
                base_stock = random.randint(100, 500)
                stock_quantity = max(0, base_stock + random.randint(-50, 50))
                
                inventory.append((
                    inventory_id, 
                    product_id, 
                    current_date.strftime("%Y-%m-%d"), 
                    stock_quantity, 
                    warehouse
                ))
                inventory_id += 1
        
        # 每周记录一次库存
        current_date += timedelta(days=7)
    
    return inventory


def populate_sample_data(db_path: str = None) -> None:
    """填充示例数据到数据库"""
    if db_path is None:
        db_path = str(get_db_path())
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # 生成数据
        print("正在生成用户数据...")
        users = generate_users(500)
        
        print("正在生成产品数据...")
        products = generate_products()
        
        print("正在生成销售数据...")
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2024, 12, 31)
        sales = generate_sales(1, users, products, start_date, end_date, 8000)
        
        print("正在生成库存数据...")
        inventory = generate_inventory(products, start_date, end_date)
        
        # 插入数据
        print("正在插入用户数据...")
        cursor.executemany(
            "INSERT INTO users (user_id, name, region, register_date, level) VALUES (?, ?, ?, ?, ?)",
            users
        )
        
        print("正在插入产品数据...")
        cursor.executemany(
            "INSERT INTO products (product_id, name, category, price) VALUES (?, ?, ?, ?)",
            products
        )
        
        print("正在插入销售数据...")
        cursor.executemany(
            "INSERT INTO sales (sale_id, date, user_id, product_id, region, quantity, amount) VALUES (?, ?, ?, ?, ?, ?, ?)",
            sales
        )
        
        print("正在插入库存数据...")
        cursor.executemany(
            "INSERT INTO inventory (inventory_id, product_id, date, stock_quantity, warehouse_region) VALUES (?, ?, ?, ?, ?)",
            inventory
        )
        
        conn.commit()
        print(f"数据填充完成！")
        print(f"  - 用户: {len(users)} 条")
        print(f"  - 产品: {len(products)} 条")
        print(f"  - 销售: {len(sales)} 条")
        print(f"  - 库存: {len(inventory)} 条")
        
    finally:
        conn.close()


if __name__ == "__main__":
    from database.db_setup import init_database
    from database.models import create_tables
    
    # 初始化数据库并填充数据
    db_path = init_database(drop_existing=True)
    populate_sample_data(str(db_path))
