import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from typing import Optional
from bson import ObjectId

from ..database import get_db
from ..models import ChatMessagePayload, PaginatedChatHistoryResponse, serialize_list
from ..auth import get_current_user
from ..utils import utc_now, encode_cursor, decode_cursor
from ..agent.graph import agent_graph
from ..agent.commands import select_workspace, team_scope
from ..services.project_service import list_projects, require_project
from ..services.todo_service import TodoService
from ..config import settings
from ..limiter import limiter

logger = logging.getLogger("todolist_api")

router = APIRouter(prefix="/api/chat", tags=["Chat"])


async def history_scope(db, user_id, project_id):
    query = {"user_id": user_id}
    if project_id is not None:
        if project_id != "personal":
            await require_project(db, user_id, project_id)
        query["project_id"] = None if project_id == "personal" else project_id
    return query


@router.get("/history", response_model=PaginatedChatHistoryResponse)
async def get_chat_history(
    project_id: Optional[str] = None,
    limit: int = Query(default=10, description="Số lượng tin nhắn trả về trong 1 trang (1-100)"),
    cursor: Optional[str] = Query(default=None, description="Con trỏ phân trang"),
    current_user = Depends(get_current_user),
    db = Depends(get_db)
):
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Cơ sở dữ liệu chưa sẵn sàng")
        
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tham số limit phải nằm trong khoảng từ 1 đến 100."
        )

    query = await history_scope(db, current_user["id"], project_id)

    if cursor:
        try:
            cursor_ts, cursor_id_str = decode_cursor(cursor)
            cursor_obj_id = ObjectId(cursor_id_str)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cursor không hợp lệ"
            )

        cursor_clause = {
            "$or": [
                {"timestamp": {"$lt": cursor_ts}},
                {"timestamp": cursor_ts, "_id": {"$lt": cursor_obj_id}}
            ]
        }
        query = {"$and": [query, cursor_clause]}

    # Sort descending by timestamp and _id to fetch older chunk relative to cursor
    sort_spec = [("timestamp", -1), ("_id", -1)]
    cursor_obj = db.chat_messages.find(query).sort(sort_spec).limit(limit + 1)
    raw_messages = await cursor_obj.to_list(length=limit + 1)

    next_cursor = None
    if len(raw_messages) > limit:
        page_messages = raw_messages[:limit]
        last_item = page_messages[-1]
        next_cursor = encode_cursor(last_item["timestamp"], str(last_item["_id"]))
    else:
        page_messages = raw_messages

    # Reverse page_messages so the items are returned in old-to-new chronological order for UI display
    page_messages.reverse()

    return {
        "items": serialize_list(page_messages),
        "next_cursor": next_cursor
    }

@router.post("")
@limiter.limit(settings.RATE_LIMIT_CHAT)
async def send_chat_message(request: Request, payload: ChatMessagePayload, current_user = Depends(get_current_user), db = Depends(get_db)):
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Cơ sở dữ liệu chưa sẵn sàng")
        
    user_id = current_user["id"]
    user_message = payload.message.strip()
    
    if not user_message:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nội dung chat không được trống")
        
    projects = await list_projects(db, user_id)
    project, query = select_workspace(user_message, projects, payload.project_id)
    project_id = project["id"] if project else None
    team = team_scope(query, project, payload.team and project_id == payload.project_id)
    page = await TodoService.get_user_todos(
        db, user_id, limit=100, project_id=project_id or "personal", team=team
    )
    context = {"user_id": user_id, "project_id": project_id, "team": team}

    # Save the original text, but send the resolved command to the graph.
    sent = await db.chat_messages.insert_one({
        **context,
        "sender": "user",
        "content": user_message,
        "timestamp": utc_now()
    })
    
    # 2. Retrieve last 10 chat messages for Agent history context
    cursor = db.chat_messages.find({
        **context, "_id": {"$lt": sent.inserted_id}
    }).sort([("timestamp", -1), ("_id", -1)]).limit(10)
    history = await cursor.to_list(length=10)
    history.reverse()
    
    # Standard format for AgentState
    formatted_history = [
        {"sender": msg["sender"], "content": msg["content"]} for msg in history
    ]
    
    formatted_history.append({"sender": "user", "content": query})

    # 5. Invoke Agent Graph
    initial_state = {
        "messages": formatted_history,
        "user_id": user_id,
        "todos": page["items"],
        "has_more": bool(page["next_cursor"]),
        "project": project,
        "projects": projects,
        "team": team,
        "tool_calls": [],
        "final_response": "",
        "should_refresh": False,
        "ask_email": False,
    }
    
    show_team = False
    ask_email = False
    try:
        final_state = await agent_graph.ainvoke(initial_state)
        show_team = final_state.get("show_team", False)
        ask_email = final_state.get("ask_email", False)
        ai_response = final_state.get("final_response", "Xin lỗi, tôi đã gặp sự cố khi xử lý thông tin.")
        should_refresh = final_state.get("should_refresh", False)
    except Exception as e:
        logger.error(f"[Chat API] Graph execution error: {e.__class__.__name__}")
        ai_response = "Đã xảy ra lỗi trong quá trình xử lý câu hỏi với AI. Vui lòng thử lại sau."
        should_refresh = False

    # 6. Save Agent Response to database
    await db.chat_messages.insert_one({
        **context,
        "sender": "assistant",
        "content": ai_response,
        "ask_email": ask_email,
        "timestamp": utc_now()
    })
    
    return {
        "project_id": project_id,
        "show_team": show_team,
        "ask_email": ask_email,
        "response": ai_response,
        "should_refresh": should_refresh
    }

@router.delete("/history")
async def clear_chat_history(project_id: Optional[str] = None, current_user = Depends(get_current_user), db = Depends(get_db)):
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Cơ sở dữ liệu chưa sẵn sàng")
        
    query = await history_scope(db, current_user["id"], project_id)
    await db.chat_messages.delete_many(query)
    return {"message": "Đã xóa lịch sử trò chuyện"}
