"""Gmail / SMTP email dispatch service for STYLEHUB OTP and account verification."""

import asyncio
import logging
import smtplib
from email.message import EmailMessage
from typing import Tuple

from app.config.settings import get_settings

logger = logging.getLogger("stylehub.email")


def is_smtp_configured() -> bool:
    cfg = get_settings()
    return bool(cfg.SMTP_USER.strip() and cfg.SMTP_PASSWORD.strip())


def _send_smtp_sync(to_email: str, subject: str, html_body: str, text_body: str) -> None:
    cfg = get_settings()
    msg = EmailMessage()
    sender_email = cfg.SMTP_FROM_EMAIL.strip() or cfg.SMTP_USER.strip()
    msg["Subject"] = subject
    msg["From"] = f"{cfg.SMTP_FROM_NAME} <{sender_email}>"
    msg["To"] = to_email
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    if cfg.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(cfg.SMTP_HOST, cfg.SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.login(cfg.SMTP_USER.strip(), cfg.SMTP_PASSWORD.strip())
            server.send_message(msg)
    else:
        with smtplib.SMTP(cfg.SMTP_HOST, cfg.SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(cfg.SMTP_USER.strip(), cfg.SMTP_PASSWORD.strip())
            server.send_message(msg)


async def send_otp_email(to_email: str, code: str, purpose: str, ttl_seconds: int) -> Tuple[bool, str]:
    """
    Dispatch a 6-digit OTP email via Gmail SMTP when configured.
    Returns (sent_via_smtp, status_message).
    """
    if not is_smtp_configured():
        return False, "SMTP not configured (running in local dev OTP mode)"

    purpose_labels = {
        "verify_email": "Verify your STYLEHUB Email",
        "login": "Your STYLEHUB Sign-In Code",
        "password_reset": "Reset your STYLEHUB Password",
    }
    subject = purpose_labels.get(purpose, "STYLEHUB Verification Code")
    minutes = max(ttl_seconds // 60, 1)

    text_body = (
        f"Your STYLEHUB verification code is: {code}\n\n"
        f"This code expires in {minutes} minute(s). Do not share it with anyone."
    )
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; border: 1px solid #e5dfd6; border-radius: 12px; background: #faf8f5;">
      <h2 style="margin: 0 0 12px; color: #161514; letter-spacing: 0.06em;">STYLEHUB</h2>
      <p style="color: #444; font-size: 15px; margin: 0 0 16px;">{subject}:</p>
      <div style="background: #161514; color: #ffffff; font-size: 28px; font-weight: bold; letter-spacing: 8px; text-align: center; padding: 16px; border-radius: 8px; margin-bottom: 16px;">
        {code}
      </div>
      <p style="color: #6b655e; font-size: 13px; margin: 0;">
        Valid for <strong>{minutes} minute(s)</strong>. If you did not request this code, you can safely ignore this email.
      </p>
    </div>
    """

    try:
        await asyncio.to_thread(_send_smtp_sync, to_email, subject, html_body, text_body)
        logger.info("Sent %s OTP email to %s via SMTP", purpose, to_email)
        return True, f"Verification code sent to {to_email}"
    except Exception as exc:
        logger.error("Failed to send OTP email to %s: %s", to_email, exc)
        raise RuntimeError(f"Gmail SMTP delivery failed: {exc}") from exc
