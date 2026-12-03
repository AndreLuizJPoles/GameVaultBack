import logging

import aiosmtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


async def send_email(*, to: str, subject: str, body: str) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    try:
        await aiosmtplib.send(
            message,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user or None,
            password=settings.smtp_password or None,
            start_tls=settings.smtp_tls,
        )
        logger.info("Email sent to %s subject=%s", to, subject)
    except Exception as exc:
        logger.warning("Failed to send email to %s: %s. Body logged for dev.", to, exc)
        logger.info("DEV EMAIL to=%s subject=%s\n%s", to, subject, body)


async def send_password_reset_email(*, to: str, token: str) -> None:
    settings = get_settings()
    reset_link = f"{settings.frontend_origin}/reset-password?token={token}"
    body = (
        "You requested a password reset for GameVault.\n\n"
        f"Open this link to reset your password:\n{reset_link}\n\n"
        "If you did not request this, ignore this email."
    )
    logger.info("Password reset link for %s: %s", to, reset_link)
    await send_email(to=to, subject="GameVault password reset", body=body)


async def send_verification_email(*, to: str, token: str) -> None:
    settings = get_settings()
    verify_link = f"{settings.frontend_origin}/verify-email?token={token}"
    body = (
        "Welcome to GameVault!\n\n"
        f"Verify your email with this link:\n{verify_link}\n\n"
        "If you did not create an account, ignore this email."
    )
    logger.info("Email verification link for %s: %s", to, verify_link)
    await send_email(to=to, subject="Verify your GameVault email", body=body)
