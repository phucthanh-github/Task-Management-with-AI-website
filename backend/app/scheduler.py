import asyncio
import logging
from datetime import timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from bson import ObjectId
from pymongo import ReturnDocument

from . import mail
from .database import get_db
from .services.todo_service import TodoService
from .utils import utc_now

logger = logging.getLogger("todolist_api")
scheduler = AsyncIOScheduler()


async def check_deadlines_job():
    db = get_db()
    if db is None or not mail.smtp_configured():
        return

    # A short lease prevents concurrent workers from claiming the same task.
    # Failed deliveries and interrupted jobs become eligible again after five minutes.
    for _ in range(100):
        now = utc_now()
        todo = await db.todos.find_one_and_update(
            {
                "status": {"$in": ["pending", "in_progress"]},
                "deadline": {"$gt": now, "$lte": now + timedelta(days=1)},
                "reminded": {"$ne": True},
                "$or": [{"reminder_lock_until": None}, {"reminder_lock_until": {"$lte": now}}],
            },
            {"$set": {"reminder_lock_until": now + timedelta(minutes=5)}},
            sort=[("deadline", 1)],
            return_document=ReturnDocument.AFTER,
        )
        if not todo:
            return

        try:
            user = await db.users.find_one({"_id": ObjectId(todo["user_id"])}, {"email": 1})
            if not user or not user.get("email"):
                continue
            sent = await asyncio.to_thread(
                mail.send_deadline_email, user["email"], todo["title"], todo["deadline"]
            )
            if sent:
                await db.todos.update_one(
                    {"_id": todo["_id"], "user_id": todo["user_id"], "deadline": todo["deadline"],
                     "reminder_lock_until": todo["reminder_lock_until"]},
                    {"$set": {"reminded": True}, "$unset": {"reminder_lock_until": ""}},
                )
        except Exception as exc:
            logger.warning("Không thể xử lý thư nhắc hạn (%s)", type(exc).__name__)


async def update_overdue_todos_job():
    db = get_db()
    if db is not None:
        await TodoService.update_overdue_todos(db)


def start_scheduler():
    if not scheduler.running:
        scheduler.add_job(check_deadlines_job, "interval", minutes=1, id="check_deadlines_job_id",
                          next_run_time=utc_now())
        scheduler.add_job(update_overdue_todos_job, "interval", minutes=1, id="update_overdue_todos_job_id")
        scheduler.start()


def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown()
