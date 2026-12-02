import ssl
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.services.send_mails import send_email


@pytest.fixture
def smtp_settings(monkeypatch):
    config = SimpleNamespace(
        smtp_server="smtp.example.com",
        smtp_port=465,
        email_login="test@example.com",
        email_password="test-password",
    )
    monkeypatch.setattr("app.services.send_mails.settings", config)
    return config


def test_send_email_success(smtp_settings, capsys):
    with patch("smtplib.SMTP_SSL") as smtp_ssl:
        server = smtp_ssl.return_value.__enter__.return_value

        send_email("user@example.com", "Hello", "Test body")

        smtp_ssl.assert_called_once()
        args, kwargs = smtp_ssl.call_args
        assert args == (smtp_settings.smtp_server, smtp_settings.smtp_port)
        assert kwargs["timeout"] == 10
        assert kwargs["context"].check_hostname
        assert kwargs["context"].verify_mode == ssl.CERT_REQUIRED
        server.login.assert_called_once_with(smtp_settings.email_login, smtp_settings.email_password)
        server.send_message.assert_called_once()
        assert "Ошибка" not in capsys.readouterr().out


@pytest.mark.usefixtures("smtp_settings")
def test_send_email_failure(capsys):
    with patch("smtplib.SMTP_SSL") as smtp_ssl:
        server = smtp_ssl.return_value.__enter__.return_value
        server.send_message.side_effect = Exception("SMTP error")

        send_email("user@example.com", "Hello", "Test body")

        assert "Ошибка при отправке: SMTP error" in capsys.readouterr().out


def test_smtp_port(smtp_settings):
    smtp_settings.smtp_port = 2465
    with patch("smtplib.SMTP_SSL") as smtp_ssl:
        send_email("user@example.com", "Hello", "Test body")
        assert smtp_ssl.call_args.args[1] == 2465
