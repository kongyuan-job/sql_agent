"""
LLM 服务封装模块
封装 DeepSeek 模型调用
"""
from typing import Optional, AsyncIterator
from langchain_deepseek import ChatDeepSeek
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.callbacks import AsyncCallbackHandler

from config import settings


class StreamingHandler(AsyncCallbackHandler):
    """流式输出处理器"""
    
    def __init__(self, callback=None):
        self.callback = callback
    
    async def on_llm_new_token(self, token: str, **kwargs) -> None:
        """当 LLM 生成新 token 时调用"""
        if self.callback:
            await self.callback(token)


class LLMService:
    """LLM 服务类"""
    
    _instance: Optional['LLMService'] = None
    _llm: Optional[ChatDeepSeek] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._llm is None:
            self._initialize_llm()
    
    def _initialize_llm(self) -> None:
        """初始化 LLM"""
        if not settings.deepseek_api_key:
            raise ValueError("DeepSeek API Key 未配置，请在 .env 文件中设置 DEEPSEEK_API_KEY")
        
        self._llm = ChatDeepSeek(
            model=settings.deepseek_model,
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            temperature=0,  # 数据分析场景使用低温度
            max_tokens=4096,
        )
    
    @property
    def llm(self) -> ChatDeepSeek:
        """获取 LLM 实例"""
        if self._llm is None:
            self._initialize_llm()
        return self._llm
    
    def invoke(self, prompt: str, system_prompt: str = None) -> str:
        """
        同步调用 LLM
        
        Args:
            prompt: 用户输入
            system_prompt: 系统提示词
        
        Returns:
            LLM 响应内容
        """
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        response = self.llm.invoke(messages)
        return response.content
    
    async def ainvoke(self, prompt: str, system_prompt: str = None) -> str:
        """
        异步调用 LLM
        
        Args:
            prompt: 用户输入
            system_prompt: 系统提示词
        
        Returns:
            LLM 响应内容
        """
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        response = await self.llm.ainvoke(messages)
        return response.content
    
    async def astream(self, prompt: str, system_prompt: str = None) -> AsyncIterator[str]:
        """
        流式调用 LLM
        
        Args:
            prompt: 用户输入
            system_prompt: 系统提示词
        
        Yields:
            生成的 token
        """
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        async for chunk in self.llm.astream(messages):
            yield chunk.content
    
    def with_structured_output(self, schema):
        """
        返回带有结构化输出的 LLM
        
        Args:
            schema: 输出结构定义（Pydantic 模型）
        
        Returns:
            配置了结构化输出的 LLM
        """
        return self.llm.with_structured_output(schema)


# 全局 LLM 服务实例
llm_service = LLMService()
