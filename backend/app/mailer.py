import logging, smtplib
from email.message import EmailMessage
from .config import settings

log = logging.getLogger("mailer")

def send_email(to: str, subject: str, body: str) -> bool:
    """Returns True if sent. Without SMTP settings the message (with its link) is only logged — dev use."""
    if not settings.smtp_host:
        log.warning("SMTP not configured; email NOT sent to %s | %s\n%s", to, subject, body)
        return False
    msg = EmailMessage(); msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, to, subject; msg.set_content(body)
    try:
        if settings.smtp_port == 465:
            s = smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=15)
        else:
            s = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15); s.starttls()
        with s:
            if settings.smtp_user: s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
        return True
    except Exception:
        log.exception("Failed to send email to %s", to)
        return False
