"""Explicit Vietnamese commands that also work without a model token."""
import re

from fastapi import HTTPException

STATUS = {"pending": "Chưa làm", "in_progress": "Đang làm", "completed": "Đã xong", "overdue": "Trễ hạn"}


def select_workspace(message, projects, selected_id):
    # A named suffix is explicit. Never guess when two projects share a name.
    match = re.search(r'\s+(?:trong|vào|ở|của)\s+dự án\s+(.+)$', message, re.I)
    if match:
        name = match[1].strip(' "“”?').casefold()
        matches = [p for p in projects if p["name"].casefold() == name]
        if len(matches) != 1:
            raise HTTPException(400, "Không xác định được một dự án duy nhất. Hãy chọn dự án trên giao diện.")
        return matches[0], message[:match.start()].strip()
    if selected_id is not None:
        for project in projects:
            if project["id"] == selected_id:
                return project, message
        raise HTTPException(404, "Không tìm thấy dự án của bạn.")
    return None, message


def info(response):
    return {"name": "InforTool", "parameters": {"response": response}}


def action(kind, **params):
    return {"name": "ActionTool", "parameters": {"action": kind, **params}}


def command_text(query):
    text = query.strip().rstrip("?").strip()
    return re.sub(r"^(?:cho tôi xem|xem|liệt kê|danh sách)\s+", "", text, flags=re.I).casefold()


def team_scope(query, project, selected_team):
    if not project or project["role"] != "manager":
        return selected_team
    text = command_text(query)
    if text in ("việc của tôi", "công việc của tôi", "task của tôi"):
        return False
    return selected_team or text in ("việc cả nhóm", "công việc cả nhóm") or text.startswith("giao lại ")


def command(query, state):
    project = state.get("project")
    members = project["members"] if project else []
    emails = {m["id"]: m["email"] for m in members}
    text = query.strip().rstrip("?").strip()
    lower = command_text(query)

    if lower in ("dự án", "dự án của tôi", "các dự án của tôi") or re.fullmatch(
        r"tôi (?:đang )?tham gia (?:những |các )?dự án nào", lower
    ):
        rows = [f"• {p['name']} ({'Quản lý' if p['role'] == 'manager' else 'Thành viên'})"
                for p in state.get("projects", [])]
        return info("\n".join(rows) or "Bạn chưa tham gia dự án nào.")
    if lower in ("thành viên", "các thành viên"):
        return info("\n".join("• " + m["email"] + (" (Quản lý)" if m["id"] == project["manager_id"] else "")
                              for m in members) or "Hãy chọn dự án để xem thành viên.")
    if lower in ("việc của tôi", "công việc của tôi", "task của tôi", "công việc", "việc cả nhóm", "công việc cả nhóm", "việc trễ hạn"):
        if lower.endswith("cả nhóm") and not state.get("team"):
            return info("Chỉ quản lý có thể xem việc cả nhóm. Hãy chọn chế độ Cả nhóm.")
        rows = []
        for todo in state["todos"]:
            if lower.endswith("của tôi") and todo["user_id"] != state["user_id"]:
                continue
            if lower == "việc trễ hạn" and todo["status"] != "overdue":
                continue
            assignee = f" · {emails[todo['user_id']]}" if todo["user_id"] in emails else ""
            deadline = todo.get("deadline")
            due = deadline.strftime(" · %d/%m/%Y %H:%M UTC") if deadline else ""
            rows.append(f"• {todo['title']} · {STATUS[todo['status']]}{assignee}{due}")
        if state.get("has_more"):
            rows.append("Chỉ xét 100 việc gần nhất. Xem thêm trên bảng công việc.")
        return info("\n".join(rows) or "Không có công việc phù hợp.")

    match = re.fullmatch(r"(?:tạo|thêm) dự án\s+(.+)", text, re.I)
    if match and "@" not in text:
        return action("create_project", name=match[1].strip(' "“”'))
    if re.fullmatch(r"(?:(?:hãy|tôi muốn|giúp tôi)\s+)?(?:thêm thành viên|mời(?: thành viên)?)(?: vào dự án(?: này)?)?", text, re.I):
        if not project:
            return info("Hãy chọn dự án bạn quản lý rồi nhập “Mời thành viên”.")
        if project["role"] != "manager":
            return info("Chỉ quản lý dự án mới có thể mời thành viên.")
        reply = info(f"Bạn muốn mời ai vào dự án “{project['name']}”? Nhập email người nhận để gửi lời mời.")
        return {**reply, "ask_email": True}
    match = re.fullmatch(r"(?:thêm|mời)\s+(?:thành viên\s+)?(\S+@\S+)", text, re.I)
    if match:
        return action("add_member", email=match[1])
    match = re.fullmatch(r'(giao lại|giao|tạo)\s+(?:(?:công việc|việc|task)\s+)?(.+?)\s+cho\s+(\S+@\S+)', text, re.I)
    if match:
        title = match[2].strip(' "“”')
        if match[1].lower() != "giao lại":
            return action("create", title=title, email=match[3])
        return match_task(state, title, "update", email=match[3])

    match = re.fullmatch(r'(tạo|thêm|hoàn thành|xóa|bắt đầu)\s+(?:công việc|việc|task)\s+(.+)', text, re.I)
    if match and not re.search(r"@|\b(?:cho|giao|gán|dự án|hạn|deadline|ngày mai|hôm nay|lúc|vào ngày|mô tả)\b", text, re.I):
        verb, title = match[1].lower(), match[2].strip(' "“”')
        if verb in ("tạo", "thêm"):
            return action("create", title=title)
        if verb == "xóa":
            return match_task(state, title, "delete")
        return match_task(state, title, "update", status="completed" if verb == "hoàn thành" else "in_progress")
    return None


def match_task(state, title, kind, **changes):
    matches = [t for t in state["todos"] if t["title"].casefold() == title.casefold()]
    if len(matches) != 1 or state.get("has_more"):
        return info("Không xác định được một việc duy nhất. Hãy kiểm tra tên hoặc thao tác trên bảng công việc.")
    return action(kind, todo_id=matches[0]["id"], **changes)
