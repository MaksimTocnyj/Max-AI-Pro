"""SMTP email delivery for Max AI account verification."""
import smtplib
import ssl
from email.message import EmailMessage
from . import config


def smtp_configured() -> bool:
    return all([config.SMTP_HOST, config.SMTP_USER, config.SMTP_PASSWORD, config.SMTP_FROM])


def send_verification(email: str, link: str) -> None:
    if not smtp_configured():
        raise RuntimeError("Email delivery is not configured")
    msg = EmailMessage()
    msg["Subject"] = "Подтвердите адрес электронной почты — Max AI"
    msg["From"] = config.SMTP_FROM
    msg["To"] = email
    msg.set_content(
        "Здравствуйте!\n\nЧтобы подтвердить адрес электронной почты Max AI, "
        "откройте ссылку (она действует 24 часа):\n\n" + link +
        "\n\nЕсли вы не создавали аккаунт, просто проигнорируйте это письмо."
    )
    context = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, context=context, timeout=20) as server:
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
    else:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)



def send_password_reset(email: str, link: str) -> None:
    if not smtp_configured():
        raise RuntimeError("Email delivery is not configured")
    msg = EmailMessage()
    msg["Subject"] = "Сброс пароля Max AI"
    msg["From"] = config.SMTP_FROM
    msg["To"] = email
    msg.set_content(
        "Здравствуйте! Для установки нового пароля Max AI откройте ссылку (действует 1 час):\n\n"
        + link + "\n\nЕсли вы не запрашивали сброс, проигнорируйте письмо."
    )
    context = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, context=context, timeout=20) as server:
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
    else:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
