"""
SSE 服务模块
实现 Server-Sent Events 流式响应
支持多内容类型（文字、表格、图表、HTML报告等）
"""
import json
from typing import AsyncIterator, Any, Optional, List, Dict
from dataclasses import dataclass, field
from enum import Enum
import uuid
from datetime import datetime


class MessageType(str, Enum):
    """SSE 消息类型"""
    # 流程状态
    START = "start"           # 会话开始
    THINKING = "thinking"     # 思考中
    DONE = "done"             # 会话结束
    
    # 内容类型
    CONTENT = "content"       # 内容块（文字/表格/图表/HTML）
    
    # 调试信息
    INTENT = "intent"         # 意图识别结果
    SQL = "sql"               # SQL 语句
    ERROR = "error"           # 错误信息


class ContentType(str, Enum):
    """内容块类型"""
    TEXT = "text"             # 纯文本
    TABLE = "table"           # 表格数据
    CHART = "chart"           # 图表配置
    HTML = "html"             # HTML 报告
    MARKDOWN = "markdown"     # Markdown 格式
    METRICS = "metrics"       # 关键指标卡片


@dataclass
class Column:
    """表格列定义"""
    key: str
    label: str
    type: str = "string"           # string, number, percent, currency, date
    format: Optional[str] = None   # 格式化规则


@dataclass
class ContentBlock:
    """内容块结构"""
    type: ContentType
    data: Any
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> dict:
        result = {
            "type": self.type.value,
            "data": self.data
        }
        if self.metadata:
            result["metadata"] = self.metadata
        return result


@dataclass
class SSEMessage:
    """SSE 消息结构"""
    type: MessageType
    content: Any
    metadata: Optional[dict] = None
    session_id: Optional[str] = None
    sequence: int = 0
    
    def to_json(self) -> str:
        """转换为 JSON 字符串"""
        data = {
            "type": self.type.value,
            "content": self.content
        }
        if self.metadata:
            data["metadata"] = self.metadata
        if self.session_id:
            data["session_id"] = self.session_id
        if self.sequence > 0:
            data["sequence"] = self.sequence
        return json.dumps(data, ensure_ascii=False)


class SSEService:
    """SSE 服务类"""
    
    @staticmethod
    def format_sse(data: str, event: str = "message") -> str:
        """
        格式化 SSE 消息
        
        Args:
            data: 消息内容
            event: 事件类型
        
        Returns:
            格式化后的 SSE 消息
        """
        return f"event: {event}\ndata: {data}\n\n"
    
    @staticmethod
    def create_message(msg_type: MessageType, content: Any, 
                       metadata: Optional[dict] = None,
                       session_id: Optional[str] = None,
                       sequence: int = 0) -> str:
        """
        创建 SSE 消息
        
        Args:
            msg_type: 消息类型
            content: 消息内容
            metadata: 元数据
            session_id: 会话ID
            sequence: 序列号
        
        Returns:
            格式化后的 SSE 消息
        """
        message = SSEMessage(
            type=msg_type, 
            content=content, 
            metadata=metadata,
            session_id=session_id,
            sequence=sequence
        )
        return SSEService.format_sse(message.to_json())
    
    @staticmethod
    async def stream_response(generator: AsyncIterator[SSEMessage]) -> AsyncIterator[str]:
        """
        流式响应生成器
        
        Args:
            generator: 消息生成器
        
        Yields:
            格式化后的 SSE 消息
        """
        async for message in generator:
            yield SSEService.format_sse(message.to_json())


# ===== 内容块构建工具 =====

def build_text_block(text: str, title: str = None) -> ContentBlock:
    """构建文本内容块"""
    metadata = {}
    if title:
        metadata["title"] = title
    return ContentBlock(
        type=ContentType.TEXT,
        data=text,
        metadata=metadata if metadata else None
    )


def build_table_block(
    columns: List[Dict[str, str]], 
    rows: List[Dict[str, Any]],
    title: str = None,
    summary: str = None
) -> ContentBlock:
    """构建表格内容块"""
    metadata = {}
    if title:
        metadata["title"] = title
    if summary:
        metadata["summary"] = summary
    
    return ContentBlock(
        type=ContentType.TABLE,
        data={
            "columns": columns,
            "rows": rows
        },
        metadata=metadata if metadata else None
    )


def build_chart_block(
    chart_type: str,
    title: str,
    dataset: List[Dict[str, Any]],
    x_axis: Dict[str, str],
    y_axis: Dict[str, str],
    series: List[Dict[str, Any]] = None,
    width: int = 400,
    height: int = 300
) -> ContentBlock:
    """构建图表内容块
    
    Args:
        chart_type: 图表类型 bar/line/pie/area/scatter
        title: 图表标题
        dataset: 数据集
        x_axis: X轴配置 {"key": "field", "label": "标签"}
        y_axis: Y轴配置 {"key": "field", "label": "标签", "format": "currency"}
        series: 系列配置
        width: 宽度
        height: 高度
    """
    return ContentBlock(
        type=ContentType.CHART,
        data={
            "chartType": chart_type,
            "title": title,
            "xAxis": x_axis,
            "yAxis": y_axis,
            "series": series or [{"key": y_axis.get("key"), "label": y_axis.get("label")}],
            "dataset": dataset
        },
        metadata={
            "renderLib": "echarts",
            "width": width,
            "height": height
        }
    )


def build_html_block(html: str, title: str = None) -> ContentBlock:
    """构建 HTML 内容块"""
    metadata = {}
    if title:
        metadata["title"] = title
    return ContentBlock(
        type=ContentType.HTML,
        data=html,
        metadata=metadata if metadata else None
    )


def build_metrics_block(metrics: List[Dict[str, Any]], layout: str = "horizontal") -> ContentBlock:
    """构建指标卡片内容块
    
    Args:
        metrics: 指标列表，每项包含:
            - label: 标签
            - value: 值
            - format: 格式 number/currency/percent
            - trend: 趋势 up/down/flat
            - changeRate: 变化率
            - compareLabel: 对比标签
        layout: 布局 horizontal/vertical
    """
    return ContentBlock(
        type=ContentType.METRICS,
        data=metrics,
        metadata={"layout": layout}
    )


def build_markdown_block(markdown: str, title: str = None) -> ContentBlock:
    """构建 Markdown 内容块"""
    metadata = {}
    if title:
        metadata["title"] = title
    return ContentBlock(
        type=ContentType.MARKDOWN,
        data=markdown,
        metadata=metadata if metadata else None
    )


# ===== 会话管理 =====

class SessionManager:
    """会话管理器"""
    
    _sessions: Dict[str, dict] = {}
    
    @classmethod
    def create_session(cls, user_id: str = None, metadata: dict = None) -> str:
        """创建新会话"""
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        cls._sessions[session_id] = {
            "session_id": session_id,
            "user_id": user_id,
            "created_at": datetime.now().isoformat(),
            "messages": [],
            "metadata": metadata or {}
        }
        return session_id
    
    @classmethod
    def get_session(cls, session_id: str) -> Optional[dict]:
        """获取会话"""
        return cls._sessions.get(session_id)
    
    @classmethod
    def add_message(cls, session_id: str, role: str, content: Any):
        """添加消息到会话"""
        if session_id in cls._sessions:
            cls._sessions[session_id]["messages"].append({
                "role": role,
                "content": content,
                "timestamp": datetime.now().isoformat()
            })
    
    @classmethod
    def get_history(cls, session_id: str) -> List[dict]:
        """获取会话历史"""
        session = cls.get_session(session_id)
        return session.get("messages", []) if session else []


def create_sse_message(msg_type: MessageType, content: Any, 
                       metadata: Optional[dict] = None) -> str:
    """
    快捷创建 SSE 消息
    
    Args:
        msg_type: 消息类型
        content: 消息内容
        metadata: 元数据
    
    Returns:
        格式化后的 SSE 消息
    """
    return SSEService.create_message(msg_type, content, metadata)
