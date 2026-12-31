from typing import Optional
from datetime import datetime
from fastapi import HTTPException
from llama_index.core.tools import FunctionTool

from ..database import get_db
from ..utils import make_utc
from ..models import MemberCreate, ProjectCreate, TodoCreate, TodoUpdate
from ..services.project_service import invite_member, create_project, require_project
from ..services.todo_service import TodoService

def parse_deadline_str(deadline: Optional[str]) -> Optional[datetime]:
    if not deadline:
        return None
    cleaned = str(deadline).strip().lower()
    if cleaned in ["", "none", "null", "không có", "không", "undefined", "n/a"]:
        return None
    
    # Try different formats
    for fmt in ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"]:
        try:
            val = str(deadline).strip().replace("Z", "+00:00")
            if "t" in val.lower():
                dt = datetime.fromisoformat(val)
                return make_utc(dt)
            dt = datetime.strptime(str(deadline).strip(), fmt)
            return make_utc(dt)
        except Exception:
            continue
            
    # Try parsing direct fromisoformat
    try:
        dt = datetime.fromisoformat(str(deadline).strip().replace("Z", "+00:00"))
        return make_utc(dt)
    except Exception:
        raise ValueError("Không thể phân tích định dạng deadline. Vui lòng gửi định dạng ISO (YYYY-MM-DDTHH:MM:SS).")

async def execute_info_tool(response: str) -> str:
    """
    InforTool: Trả lời các câu hỏi về công việc hoặc chitchat xã giao.
    Đầu vào 'response' là văn bản phản hồi đã được LLM chuẩn bị sẵn.
    """
    return response

async def execute_action_tool(
    action: str,
    user_id: str,
    project_id: Optional[str] = None,
    name: Optional[str] = None,
    email: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    status: Optional[str] = None,
    deadline: Optional[str] = None,
    todo_id: Optional[str] = None,
) -> str:
    """Manage projects and tasks using the authenticated actor and selected workspace."""
    db = get_db()
    if db is None:
        raise HTTPException(503, "Cơ sở dữ liệu chưa sẵn sàng.")
    if action == "create_project":
        project = await create_project(db, user_id, ProjectCreate(name=name))
        return f"Đã tạo dự án {project['name']}. Chọn dự án để mời thành viên hoặc giao việc."
    if action == "add_member":
        if not project_id:
            raise HTTPException(400, "Hãy chọn dự án để thêm thành viên.")
        project = await invite_member(db, user_id, project_id, MemberCreate(email=email))
        return f"Đã gửi lời mời tham gia dự án {project['name']} tới {email}. Bạn có thể giao việc sau khi người nhận xác nhận."

    changes = {k: v for k, v in (("title", title), ("description", description), ("status", status)) if v is not None}
    if deadline is not None:
        changes["deadline"] = parse_deadline_str(deadline)
    if email is not None:
        if not project_id:
            raise HTTPException(400, "Hãy chọn dự án để giao việc.")
        project = await require_project(db, user_id, project_id, manager=True)
        member = next((m for m in project["members"] if m["email"] == email.lower()), None)
        if not member:
            raise HTTPException(400, "Người thực hiện chưa tham gia dự án.")
        changes["assignee_id"] = member["id"]

    recipient = f" cho {email}" if email else ""
    if action == "create":
        todo = await TodoService.create_todo(db, user_id, TodoCreate(project_id=project_id, **changes))
        return f"Đã tạo việc “{todo['title']}”{recipient}."
    if action == "update" and todo_id and changes:
        todo = await TodoService.update_todo(db, user_id, todo_id, TodoUpdate(**changes), project_id or "personal")
        return f"Đã cập nhật việc “{todo['title']}”{recipient}."
    if action == "delete" and todo_id:
        result = await TodoService.delete_todo(db, user_id, todo_id, project_id or "personal")
        return result["message"]
    raise HTTPException(400, "Thiếu thông tin hoặc thao tác không hợp lệ.")


InforTool = FunctionTool.from_defaults(async_fn=execute_info_tool, name="InforTool")
ActionTool = FunctionTool.from_defaults(async_fn=execute_action_tool, name="ActionTool")
