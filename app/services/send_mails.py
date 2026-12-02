import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.core.config import settings


def send_email(to: str, subject: str, body: str) -> None:
    login = settings.email_login

    msg = MIMEMultipart()
    msg["From"] = login
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain", "utf-8"))

    try:
        with smtplib.SMTP_SSL(
            settings.smtp_server,
            settings.smtp_port,
            timeout=10,
            context=ssl.create_default_context(),
        ) as server:
            server.login(login, settings.email_password)
            server.send_message(msg)
    except Exception as e:
        print(f"Ошибка при отправке: {e}")
