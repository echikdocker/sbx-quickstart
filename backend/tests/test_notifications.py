"""Unit tests for the send_status_change_notification service."""

import smtplib
from unittest.mock import MagicMock, patch

import pytest

from app.services.notifications import send_status_change_notification


SMTP_ENV = {
    "SMTP_HOST": "smtp.example.com",
    "SMTP_PORT": "587",
    "SMTP_USER": "devboard@example.com",
    "SMTP_PASS": "secret",
}


@pytest.mark.asyncio
async def test_send_notification_calls_send_message(monkeypatch):
    """Happy path: send_message is called with the right recipient."""
    for k, v in SMTP_ENV.items():
        monkeypatch.setenv(k, v)

    mock_smtp_instance = MagicMock()
    mock_smtp_cls = MagicMock(return_value=mock_smtp_instance)
    # Make the context-manager protocol work
    mock_smtp_cls.return_value.__enter__ = MagicMock(return_value=mock_smtp_instance)
    mock_smtp_cls.return_value.__exit__ = MagicMock(return_value=False)

    with patch("app.services.notifications.smtplib.SMTP", mock_smtp_cls):
        await send_status_change_notification(
            issue_id=42,
            issue_title="Login page crashes",
            old_status="open",
            new_status="in_progress",
            reporter_email="reporter@example.com",
        )

    mock_smtp_cls.assert_called_once_with("smtp.example.com", 587)
    mock_smtp_instance.starttls.assert_called_once()
    mock_smtp_instance.login.assert_called_once_with("devboard@example.com", "secret")
    mock_smtp_instance.send_message.assert_called_once()

    sent_msg = mock_smtp_instance.send_message.call_args[0][0]
    assert sent_msg["To"] == "reporter@example.com"
    assert "42" in sent_msg["Subject"]
    assert "Login page crashes" in sent_msg.get_content()
    assert "in_progress" in sent_msg.get_content()


@pytest.mark.asyncio
async def test_no_smtp_config_skips_send(monkeypatch):
    """If SMTP env vars are missing, no email is sent and no exception raised."""
    for k in SMTP_ENV:
        monkeypatch.delenv(k, raising=False)

    with patch("app.services.notifications.smtplib.SMTP") as mock_smtp_cls:
        await send_status_change_notification(
            issue_id=1,
            issue_title="Some issue",
            old_status="open",
            new_status="closed",
            reporter_email="reporter@example.com",
        )
    mock_smtp_cls.assert_not_called()


@pytest.mark.asyncio
async def test_no_reporter_email_skips_send(monkeypatch):
    """If reporter_email is None, no email is sent and no exception raised."""
    for k, v in SMTP_ENV.items():
        monkeypatch.setenv(k, v)

    with patch("app.services.notifications.smtplib.SMTP") as mock_smtp_cls:
        await send_status_change_notification(
            issue_id=1,
            issue_title="Some issue",
            old_status="open",
            new_status="closed",
            reporter_email=None,
        )
    mock_smtp_cls.assert_not_called()


@pytest.mark.asyncio
async def test_smtp_error_does_not_raise(monkeypatch):
    """If SMTP raises an exception, the function logs and returns without re-raising."""
    for k, v in SMTP_ENV.items():
        monkeypatch.setenv(k, v)

    mock_smtp_instance = MagicMock()
    mock_smtp_instance.send_message.side_effect = smtplib.SMTPException("connection refused")
    mock_smtp_cls = MagicMock()
    mock_smtp_cls.return_value.__enter__ = MagicMock(return_value=mock_smtp_instance)
    mock_smtp_cls.return_value.__exit__ = MagicMock(return_value=False)

    with patch("app.services.notifications.smtplib.SMTP", mock_smtp_cls):
        # Should not raise
        await send_status_change_notification(
            issue_id=5,
            issue_title="Crash bug",
            old_status="open",
            new_status="resolved",
            reporter_email="reporter@example.com",
        )
