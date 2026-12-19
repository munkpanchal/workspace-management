import smtplib
from email.message import EmailMessage

from app.core.config import get_settings


def send_mail(
    to: list[str],
    subject: str,
    body: str,
    attachment: tuple[str, bytes, str] | None = None,
) -> None:
    """Plain SMTP. Raises on failure so the Celery task can retry."""
    s = get_settings()
    if not s.smtp_host:
        raise RuntimeError("SMTP is not configured")
    msg = EmailMessage()
    msg["From"] = s.mail_from
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.set_content(body)
    if attachment:
        name, data, mime = attachment
        main, _, sub = mime.partition("/")
        msg.add_attachment(data, maintype=main, subtype=sub, filename=name)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
        if s.smtp_starttls:
            smtp.starttls()
        if s.smtp_user and s.smtp_password:
            smtp.login(s.smtp_user, s.smtp_password.get_secret_value())
        smtp.send_message(msg)
