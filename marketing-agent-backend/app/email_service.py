from email.message import EmailMessage
from html import escape
import smtplib

from app.config import settings


def send_password_reset_email(email: str, full_name: str, token: str) -> None:
    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("SMTP_HOST and SMTP_FROM_EMAIL are required")

    reset_url = f"{settings.dashboard_url.rstrip('/')}/reset-password?token={token}"
    safe_name = escape(full_name)
    message = EmailMessage()
    message["Subject"] = "Reset your Marketing Agent password"
    message["From"] = settings.smtp_from_email
    message["To"] = email
    message.set_content(
        f"Hello {full_name},\n\n"
        "Use this link to reset your password. It expires in 30 minutes:\n\n"
        f"{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )
    message.add_alternative(
        f"""
        <html><body>
          <p>Hello {safe_name},</p>
          <p>Use the link below to reset your password. It expires in 30 minutes.</p>
          <p><a href="{reset_url}">Reset password</a></p>
          <p>If you did not request this, you can ignore this email.</p>
        </body></html>
        """,
        subtype="html",
    )

    smtp_class = smtplib.SMTP_SSL if settings.smtp_ssl else smtplib.SMTP
    with smtp_class(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_starttls and not settings.smtp_ssl:
            smtp.starttls()
        if settings.smtp_username and settings.smtp_password:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
