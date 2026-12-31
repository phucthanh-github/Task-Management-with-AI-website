import logging
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from html import escape

from .config import settings
from .utils import make_utc

logger = logging.getLogger("todolist_api")
VIETNAM = timezone(timedelta(hours=7))


def smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_EMAIL.strip() not in ("", "your_email@gmail.com")
                and settings.SMTP_PASSWORD.strip() not in ("", "your_gmail_app_password"))


def _send(to_email: str, subject: str, message: str, action: str, url: str) -> bool:
    if not smtp_configured():
        return False
    try:
        mail = EmailMessage()
        mail["From"] = settings.SMTP_EMAIL
        mail["To"] = to_email
        mail["Subject"] = subject
        mail.set_content(f"{message}\n\n{action}\n{url}\n\nTodo List AI")
        mail.add_alternative(f"""
        <div lang="vi" style="font:16px/1.6 Arial,sans-serif;color:#172e29;max-width:540px;margin:auto;padding:24px">
          <strong style="color:#10584c">Todo List AI</strong>
          <h2>{escape(subject)}</h2>
          <p>{escape(message).replace(chr(10), '<br>')}</p>
          <a href="{escape(url)}" style="display:inline-block;color:white;background:#10584c;padding:12px 20px;border-radius:8px">{escape(action)}</a>
          <p style="font-size:13px;color:#62736f">Nếu nút không hoạt động, hãy mở liên kết sau trong trình duyệt.</p>
          <p style="font-size:13px;overflow-wrap:anywhere">{escape(url)}</p>
        </div>""", subtype="html")
        context = ssl.create_default_context()
        if settings.SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, 465, timeout=12, context=context)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12)
        try:
            if settings.SMTP_PORT != 465:
                server.starttls(context=context)
            server.login(settings.SMTP_EMAIL, settings.SMTP_PASSWORD)
            return not server.send_message(mail)
        finally:
            server.close()
    except (OSError, ValueError, smtplib.SMTPException) as exc:
        logger.warning("Gửi email thất bại (%s)", type(exc).__name__)
        return False


def send_invitation_email(to_email: str, project: str, inviter: str, token: str) -> bool:
    url = f"{settings.FRONTEND_URL.rstrip('/')}/#invite={token}"
    message = (
        f"{inviter} mời bạn tham gia dự án “{project}”.\n\n"
        f"Đăng nhập hoặc đăng ký bằng {to_email}, sau đó chọn “Xác nhận tham gia”. "
        "Liên kết có hiệu lực trong 7 ngày. Nếu không muốn tham gia, bạn có thể bỏ qua thư này."
    )
    return _send(to_email, "Lời mời tham gia dự án", message, "Xem lời mời", url)


def send_deadline_email(to_email: str, todo_title: str, deadline: datetime) -> bool:
    local = make_utc(deadline).astimezone(VIETNAM)
    message = (
        f"Công việc “{todo_title}” của bạn sẽ đến hạn trong vòng 24 giờ tới.\n"
        f"Hạn chót là {local:%H:%M ngày %d/%m/%Y} (giờ Việt Nam, UTC+7)."
    )
    return _send(to_email, "Công việc sắp đến hạn", message, "Mở Todo List AI", settings.FRONTEND_URL)
