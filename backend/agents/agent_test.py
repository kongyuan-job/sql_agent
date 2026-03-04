from dataclasses import dataclass
from typing import List, Annotated

from langchain.agents import create_agent, AgentState
from langchain.tools import tool, ToolRuntime
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import InjectedToolCallId
from langgraph.prebuilt import InjectedState
from langgraph.types import Command
from langchain_deepseek import ChatDeepSeek

from config import settings
from dotenv import load_dotenv

load_dotenv()


class CustomerAgentState(AgentState):
    attach: List[dict]


@dataclass
class TestContext:
    user_id: str


@tool("generate_report")
def report(
        report_prompt: str,
        file_type: str,
        runtime: ToolRuntime[TestContext],
        state: CustomerAgentState,
        tool_call_id: Annotated[str, InjectedToolCallId]
) -> Command:
    """
    根据用户的需求生成报告
    report_prompt: 报告需求模板
    file_type: 文件类型, 默认html
    """
    print("report_prompt", report_prompt)
    print("file_type", file_type)
    print("context", runtime.context)
    print("state", state)
    print("tool_call_id", tool_call_id)

    result = {
        "filename": "年度报告",
        "fileId": "sssdfsdfsfsdf",
        "file_type": file_type
    }

    # 获取现有的 attach 列表并追加新结果
    attach = state.get("attach", [])
    attach.append(result)

    print("state after", state)

    # 使用 Command 返回，同时包含 ToolMessage 和 state 更新
    return Command(
        update={
            "messages": [
                ToolMessage(
                    content=f"报告生成成功: {result['filename']}",
                    tool_call_id=tool_call_id,
                    name="generate_report"
                )
            ],
            "attach": attach
        }
    )


@tool("generate_report")
def report1(
        report_prompt: str,
        file_type: str,
        runtime: ToolRuntime[TestContext],
        state: Annotated[dict, InjectedState],
):
    """
    根据用户的需求生成报告
    report_prompt: 报告需求模板
    file_type: 文件类型, 默认html
    """
    print("report_prompt", report_prompt)
    print("file_type", file_type)
    print("context", runtime.context)
    print("state", state)

    result = {
        "filename": "年度报告",
        "fileId": "sssdfsdfsfsdf",
        "file_type": file_type
    }

    # 直接修改 state
    if "attach" not in state:
        state["attach"] = []
    state["attach"].append(result)

    print("state after", state)

    # 使用 Command 返回，同时包含 ToolMessage 和 state 更新
    return result


model = ChatDeepSeek(
    model=settings.deepseek_model,
    api_key=settings.deepseek_api_key,
    base_url=settings.deepseek_base_url,
    temperature=0,  # 数据分析场景使用低温度
    max_tokens=4096,
)

agent = create_agent(
    model=model,
    tools=[report1],
    system_prompt="你是一个助手, 不要询问用户，直接处理",
    context_schema=TestContext,
    state_schema=CustomerAgentState
)

context = TestContext(user_id="1")

result = agent.invoke(
    input={
        "attach": [],
        "messages": HumanMessage(content="帮我生成一个年度销售报告，需要html格式。 用户数据：GMV 1000万RMB，日活10w.")
    },
    context=context
)

print(result)
print(context)
