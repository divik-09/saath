"""Notifications: always stored in-app; also emailed when SMTP is configured."""
import logging
import smtplib
import threading
from email.message import EmailMessage

from sqlalchemy.orm import Session

from .config import get_settings
from .models import Notification, User

log = logging.getLogger("saath.notify")


def _send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from or s.smtp_user, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
    except Exception:  # an email failure must never break a booking
        log.exception("email to %s failed", to)


def notify(db: Session, user: User, kind: str, title: str, body: str = "", pool_id: int | None = None) -> None:
    """Add an in-app notification (caller commits) and fire an email in the background."""
    db.add(Notification(user_id=user.id, kind=kind, title=title, body=body, pool_id=pool_id))
    s = get_settings()
    if s.smtp_host and s.smtp_user:
        link = f"\n\nOpen: {s.public_url}/pool/{pool_id}" if pool_id else ""
        threading.Thread(
            target=_send_email, args=(user.email, f"{s.app_name}: {title}", f"{body}{link}"), daemon=True
        ).start()
