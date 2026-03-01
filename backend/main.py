"""
DataAgent FastAPI 主入口
支持标准 API 接口和多内容类型 SSE 流式响应
"""
import sys
from pathlib import Path
from typing import Optional, List, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from config import settings
from database.db_setup import init_database, get_db_path
from database.sample_data import populate_sample_data
from database.models import get_schema_description
from agents.data_agent import data_agent
from services.sse_service import (
    SSEService, SSEMessage, MessageType, 
    SessionManager, ContentBlock,
    build_text_block, build_table_block, build_chart_block, 
    build_html_block, build_metrics_block
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化数据库
    db_path = get_db_path()
    if not db_path.exists():
        print("数据库不存在，正在初始化...")
        init_database(drop_existing=True)
        populate_sample_data(str(db_path))
        print("数据库初始化完成！")
    yield
    # 关闭时清理
    print("应用关闭")


# 创建 FastAPI 应用
app = FastAPI(
    title="DataAgent API",
    description="智能数据交互系统 API",
    version="1.0.0",
    lifespan=lifespan
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 请求模型
class ChatRequest(BaseModel):
    """对话请求"""
    question: str = Field(..., description="用户问题")
    session_id: Optional[str] = Field(None, description="会话ID，用于多轮对话")
    user_id: Optional[str] = Field(None, description="用户ID")
    context: Optional[dict] = Field(None, description="扩展上下文")


class SessionRequest(BaseModel):
    """创建会话请求"""
    user_id: Optional[str] = None
    metadata: Optional[dict] = None


class QueryRequest(BaseModel):
    """查询请求（兼容旧接口）"""
    question: str
    chat_history: Optional[List[dict]] = None


class InitDatabaseRequest(BaseModel):
    """初始化数据库请求"""
    force: bool = False


# 响应模型
class ContentBlockSchema(BaseModel):
    """内容块"""
    type: str
    data: Any = None
    metadata: Optional[dict] = None


class ChatResponse(BaseModel):
    """对话响应"""
    success: bool
    session_id: str
    intent: Optional[str] = None
    content: List[ContentBlockSchema] = []
    raw_sql: Optional[str] = None
    raw_data: Optional[List[dict]] = None
    error: Optional[str] = None


# API 路由
@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "service": "DataAgent API"}


@app.get("/api/schema")
async def get_schema():
    """获取数据库表结构"""
    try:
        schema = get_schema_description()
        return {"success": True, "schema": schema}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===== 会话管理接口 =====

@app.post("/api/session")
async def create_session(request: SessionRequest = None):
    """
    创建新会话
    """
    request = request or SessionRequest()
    session_id = SessionManager.create_session(
        user_id=request.user_id,
        metadata=request.metadata
    )
    return {
        "success": True,
        "session_id": session_id
    }


@app.get("/api/session/{session_id}")
async def get_session(session_id: str):
    """
    获取会话信息
    """
    session = SessionManager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return session


@app.get("/api/session/{session_id}/history")
async def get_session_history(session_id: str):
    """
    获取会话历史
    """
    history = SessionManager.get_history(session_id)
    if history is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"session_id": session_id, "history": history}


# ===== 对话接口 =====

@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    对话接口（同步）
    返回完整的对话结果
    """
    # 创建或获取会话
    session_id = request.session_id or SessionManager.create_session(request.user_id)
    session = SessionManager.get_session(session_id)
    
    # 获取历史消息
    chat_history = session.get("messages", []) if session else []
    
    # 记录用户消息
    SessionManager.add_message(session_id, "user", request.question)
    
    try:
        result = data_agent.process_question(
            question=request.question,
            chat_history=chat_history
        )
        
        # 记录助手回复
        SessionManager.add_message(session_id, "assistant", result.get("answer", ""))
        
        return {
            "success": True,
            "session_id": session_id,
            "content": [{"type": "text", "data": result.get("answer", "")}],
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    对话接口（SSE 流式）
    支持多内容类型：文字、表格、图表、HTML报告
    """
    # 创建或获取会话
    session_id = request.session_id or SessionManager.create_session(request.user_id)
    session = SessionManager.get_session(session_id)
    
    # 获取历史消息
    chat_history = session.get("messages", []) if session else []
    
    # 记录用户消息
    SessionManager.add_message(session_id, "user", request.question)
    
    async def generate():
        sequence = 0
        
        # 发送会话开始
        yield SSEService.format_sse(
            SSEMessage(type=MessageType.START, content={}, session_id=session_id).to_json()
        )
        
        try:
            async for message in data_agent.process_question_stream(
                question=request.question,
                chat_history=chat_history
            ):
                # 转换消息格式
                if message.type == MessageType.CONTENT:
                    sequence += 1
                    message.sequence = sequence
                    message.session_id = session_id
                elif message.type == MessageType.DONE:
                    message.session_id = session_id
                    # 记录完整回复
                    SessionManager.add_message(session_id, "assistant", "[流式回复完成]")
                else:
                    message.session_id = session_id
                
                yield SSEService.format_sse(message.to_json())
                
        except Exception as e:
            yield SSEService.format_sse(
                SSEMessage(type=MessageType.ERROR, content=str(e), session_id=session_id).to_json()
            )
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Session-Id": session_id
        }
    )


# ===== 兼容旧接口 =====


@app.post("/api/database/init")
async def init_db(request: InitDatabaseRequest):
    """初始化数据库"""
    try:
        db_path = init_database(drop_existing=request.force)
        populate_sample_data(str(db_path))
        return {
            "success": True,
            "message": "数据库初始化成功",
            "path": str(db_path)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/database/status")
async def db_status():
    """获取数据库状态"""
    try:
        db_path = get_db_path()
        exists = db_path.exists()
        size = db_path.stat().st_size if exists else 0
        
        return {
            "exists": exists,
            "path": str(db_path),
            "size_bytes": size,
            "size_mb": round(size / 1024 / 1024, 2) if size > 0 else 0
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# 主入口
if __name__ == "__main__":
    import uvicorn
    import mlflow
    from dotenv import load_dotenv

    load_dotenv()
    mlflow.langchain.autolog()
    mlflow.openai.autolog()

    print(f"启动 DataAgent API 服务...")
    print(f"地址: http://{settings.api_host}:{settings.api_port}")
    print(f"文档: http://{settings.api_host}:{settings.api_port}/docs")
    
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )
