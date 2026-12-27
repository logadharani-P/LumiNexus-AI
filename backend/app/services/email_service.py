"""Email integration.

Email is only reported as sent when the configured SMTP provider accepted the
message. Otherwise the record is persisted as ``skipped`` with an explicit
reason, so the UI never claims a delivery that did not happen.
"""

import smtplib
from email.message import EmailMessage
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import EmailStatus, EmailRecord


def _smtp_enabled() -> bool:
    settings = get_settings()
    return settings.smtp_enabled and bool(settings.smtp_host)


def send_email(
    db: Session,
    recipient: str,
    subject: str,
    body: str,
    template: str = "generic",
    actor_id: str | None = None,
) -> EmailRecord:
    settings = get_settings()
    record = EmailRecord(
        recipient=recipient,
        subject=subject,
        body=body,
        template=template,
        status=EmailStatus.DRAFT,
        provider="smtp" if _smtp_enabled() else "none",
    )
    db.add(record)
    db.flush()

    if not _smtp_enabled():
        record.status = EmailStatus.SKIPPED
        record.error = (
            "SMTP not configured (SMTP_ENABLED=false). Email is recorded as skipped; "
            "no provider was contacted."
        )
        db.commit()
        return record

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message.set_content(body)

    try:
        if settings.smtp_use_tls:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                server.starttls()
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(message)
        record.status = EmailStatus.SENT
        record.sent_at = record.created_at
        record.error = None
    except Exception as exc:  # pragma: no cover - depends on external provider
        record.status = EmailStatus.FAILED
        record.error = str(exc)[:1000]
    db.commit()
    return record


def leave_email_body(employee_name: str, start: str, end: str, reason: str) -> str:
    return (
        f"Dear {employee_name},\n\n"
        f"Please find below a leave request submitted through Luminexus AI.\n"
        f"From: {start}\nTo: {end}\nReason: {reason}\n\n"
        f"This request is pending municipal review.\n\nRegards,\nLuminexus AI"
    )