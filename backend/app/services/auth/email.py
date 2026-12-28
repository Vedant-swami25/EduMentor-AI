"""Configurable SMTP email delivery helper for password resets (zero hardcoded creds).

When SMTP_HOST is not configured, returns False honestly without pretending an email
was sent. In production, raw reset tokens are NEVER returned in API responses.
"""
from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("email_service")


def is_email_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_FROM)


def _send_smtp_sync(to_email: str, subject: str, body_text: str) -> None:
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)

    if settings.SMTP_USE_SSL:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
    else:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)


async def send_password_reset_email(to_email: str, reset_token: str) -> bool:
    """Attempt to deliver a password reset link via configured SMTP. Returns True if sent."""
    if not is_email_configured():
        return False

    reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={reset_token}"
    body = (
        "You requested a password reset for your EduMentorAI account.\n\n"
        f"Reset your password here (expires in {settings.RESET_TOKEN_EXPIRE_MINUTES} minutes):\n"
        f"{reset_url}\n\n"
        "If you did not request this, you can safely ignore this email."
    )
    try:
        await asyncio.to_thread(
            _send_smtp_sync,
            to_email,
            "Reset your EduMentorAI password",
            body,
        )
        logger.info("password_reset_email_sent")
        return True
    except Exception as exc:
        logger.error("password_reset_email_failed", error_type=type(exc).__name__)
        return False
