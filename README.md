# DataAgent 智能数据交互系统

## 项目简介

DataAgent 是一个智能数据交互系统，支持：
- **问数**：自然语言查询数据库
- **归因分析**：分析数据变化原因
- **报告生成**：生成结构化分析报告

## 技术栈

- **后端**：Python + FastAPI + LangChain + DeepSeek
- **前端**：Vue 3 + Vite
- **数据库**：SQLite

## 快速开始

### 1. 环境要求

- Python 3.10+
- Node.js 18+

### 2. 配置

复制并编辑环境变量文件：

```bash
cd backend
copy .env .env
# 编辑 .env 文件，设置 DEEPSEEK_API_KEY
```

### 3. 安装依赖

```bash
# 后端
cd backend
pip install -r requirements.txt

# 前端
cd ../frontend
npm install
```

### 4. 启动服务

```bash
# 方式一：使用启动脚本
start.bat

# 方式二：分别启动
# 终端1 - 后端
cd backend
python main.py

# 终端2 - 前端
cd frontend
npm run dev
```

### 5. 访问应用

- 前端：http://localhost:5173
- API 文档：http://127.0.0.1:8000/docs

## 项目结构

```
sqlagent/
├── backend/                 # 后端代码
│   ├── main.py             # FastAPI 入口
│   ├── config.py           # 配置管理
│   ├── database/           # 数据库模块
│   │   ├── models.py       # 表结构定义
│   │   ├── db_setup.py     # 数据库初始化
│   │   └── sample_data.py  # 示例数据
│   ├── agents/             # Agent 模块
│   │   ├── data_agent.py   # 主 Agent
│   │   └── tools/          # 工具集
│   │       ├── intent_tool.py
│   │       ├── sql_tool.py
│   │       ├── attribution_tool.py
│   │       └── report_tool.py
│   ├── services/           # 服务层
│   │   ├── llm_service.py  # LLM 封装
│   │   └── sse_service.py  # SSE 响应
│   └── requirements.txt
├── frontend/               # 前端代码
│   ├── src/
│   │   ├── App.vue
│   │   ├── components/
│   │   └── services/
│   └── package.json
└── data/                   # SQLite 数据库
```

## 使用示例

### 问数
- "2024年销售额是多少？"
- "各区域销售额对比"
- "最近一个月新增用户数"

### 归因分析
- "为什么2月销售额环比下降？"
- "新增用户数增长的核心因素是什么？"

### 报告生成
- "生成2024年Q1运营数据报告"
- "输出月度用户留存分析报告"

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| /api/query | POST | 处理用户问题 |
| /api/query/stream | POST | SSE 流式响应 |
| /api/schema | GET | 获取数据库表结构 |
| /api/database/status | GET | 获取数据库状态 |
| /api/database/init | POST | 初始化数据库 |
