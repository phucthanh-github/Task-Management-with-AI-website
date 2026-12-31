import json
import re
from typing import List, Dict, Any, Optional, TypedDict

from fastapi import HTTPException
from langgraph.graph import StateGraph, END
import httpx

from ..config import settings
from .commands import command, info
from .groq import ToolPlan, call_groq_api, groq_error_message
from .tools import execute_info_tool, execute_action_tool
from .prompts import get_system_prompt
from ..utils import utc_now

# Define the State format for LangGraph
class AgentState(TypedDict):
    messages: List[Dict[str, str]]        # Recent messages in the thread (max 10)
    user_id: str                          # Owner of the conversation
    todos: List[Dict[str, Any]]           # Contextual current tasks list
    tool_calls: List[Dict[str, Any]]      # Extracted tool calls to be executed
    final_response: str                   # Response to send back to the user
    should_refresh: bool                  # Hint for frontend to reload todo lists
    show_team: bool
    project: Optional[dict]
    projects: List[dict]
    team: bool
    has_more: bool
    ask_email: bool


async def llm_node(state: AgentState) -> Dict[str, Any]:
    query = state["messages"][-1]["content"]
    local = command(query, state)
    if local:
        return {"tool_calls": [local], "ask_email": local.get("ask_email", False)}
    if not settings.groq_enabled:
        return {"tool_calls": [info("Máy chủ chưa cấu hình Groq. Bạn vẫn có thể dùng “Việc của tôi” hoặc “Dự án của tôi”.")]}

    project = state.get("project")
    context = {
        "workspace": project["name"] if project else "Cá nhân",
        "role": project["role"] if project else None,
        "team": state.get("team", False),
        "has_more": state.get("has_more", False),
        "todos": [
            {**{k: t.get(k) for k in ("id", "title", "description", "status", "deadline")},
             "mine": t["user_id"] == state["user_id"]}
            for t in state["todos"]
        ],
    }
    prompt = get_system_prompt(
        current_time=utc_now().isoformat(),
        todos_context=json.dumps(context, ensure_ascii=False, default=str),
        chat_history=json.dumps(state["messages"][:-1], ensure_ascii=False),
    )
    try:
        raw = await call_groq_api(query, prompt)
        plan = ToolPlan.model_validate_json(raw)
        calls = [{"name": item.tool, "parameters": item.parameters} for item in plan.calls]
        # Only report actual service results for plans that change data.
        actions = [call for call in calls if call["name"] == "ActionTool"]
        return {"tool_calls": actions or calls}
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError) as exc:
        return {"tool_calls": [info(groq_error_message(exc))]}


async def tool_node(state: AgentState) -> Dict[str, Any]:
    current, *remaining = state["tool_calls"]
    refresh = state.get("should_refresh", False)
    show_team = state.get("show_team", False)
    try:
        params = dict(current["parameters"])
        if current["name"] == "ActionTool":
            project = state.get("project")
            project_id = project["id"] if project else None
            # The model cannot choose the actor or switch the workspace.
            params.pop("user_id", None)
            if params.pop("project_id", project_id) != project_id:
                raise HTTPException(400, "Hãy chọn đúng dự án trước khi thao tác.")
            if params.get("action") in ("update", "delete"):
                if not any(t["id"] == params.get("todo_id") for t in state["todos"]):
                    raise HTTPException(404, "Không tìm thấy công việc trong danh sách hiện tại.")
            query = state["messages"][-1]["content"].lower()
            emails = re.findall(r"[\w.+-]+@[\w.-]+\.[a-z]+", query)
            email = params.get("email")
            if params.get("action") == "add_member":
                invitation = command(query, state)
                if not invitation or invitation["parameters"] != {"action": "add_member", "email": (email or "").lower()}:
                    raise HTTPException(400, "Để gửi thư mời, hãy nhập “Mời ten@gmail.com” trong dự án.")
            if email is not None and email.lower() not in emails:
                raise HTTPException(400, "Vui lòng ghi rõ email người nhận trong yêu cầu.")
            if params.get("action") == "create" and not email and (emails or re.search(r"\b(giao|gán)\b", query)):
                raise HTTPException(400, "Hãy ghi rõ email thành viên cần giao việc.")
            res = await execute_action_tool(user_id=state["user_id"], project_id=project_id, **params)
            refresh = True
            if email and params["action"] in ("create", "update"):
                show_team = True
        elif current["name"] == "WorkspaceTool":
            lookup = {
                "list_projects": "Dự án của tôi",
                "list_members": "Thành viên",
                "list_mine": "Việc của tôi",
                "list_team": "Việc cả nhóm",
            }.get(params.get("action"))
            if not lookup:
                raise ValueError
            res = command(lookup, state)["parameters"]["response"]
        elif current["name"] == "InforTool":
            res = await execute_info_tool(**params)
            if not isinstance(res, str):
                raise ValueError
        else:
            raise ValueError
    except HTTPException as exc:
        res, remaining = exc.detail, []
    except (TypeError, ValueError):
        res, remaining = "Thông tin chưa hợp lệ. Hãy kiểm tra tên, email hoặc hạn chót.", []
    except Exception:
        res, remaining = "Không thực hiện được thao tác. Vui lòng thử lại.", []

    return {
        "tool_calls": remaining,
        "should_refresh": refresh,
        "show_team": show_team,
        "final_response": "\n".join(filter(None, [state.get("final_response"), res])),
    }


# --- COMPILE STATE GRAPH ---

# Initialize graph builder
builder = StateGraph(AgentState)

# Add node definitions
builder.add_node("llm_node", llm_node)
builder.add_node("tool_node", tool_node)

# Set starting point
builder.set_entry_point("llm_node")

# Routing logic after LLM call and Tool execution
def router(state: AgentState) -> str:
    # If there are still tool calls remaining in the plan, continue executing them.
    # Otherwise, finish the execution.
    if state.get("tool_calls"):
        return "tool_node"
    return "end"

# Establish graph edges
builder.add_conditional_edges(
    "llm_node",
    router,
    {
        "tool_node": "tool_node",
        "end": END
    }
)

# After tool execution, check if there are more tools left in the list
builder.add_conditional_edges(
    "tool_node",
    router,
    {
        "tool_node": "tool_node",
        "end": END
    }
)

# Finalize the compiled Graph
agent_graph = builder.compile()
