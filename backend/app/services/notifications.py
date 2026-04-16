"""
Notification service for DevBoard.

Sends email notifications when an issue's status changes.
SMTP config is read from environment variables:
  SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS
"""

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Optional

logger = logging.getLogger(__name__)


async def send_status_change_notification(
    issue_id: int,
    issue_title: str,
    old_status: str,
    new_status: str,
    assignee_email: Optional[str] = None,
    reporter_email: Optional[str] = None,
) -> None:
    """
    Notify the issue reporter when an issue status changes.

    Reads SMTP config from environment variables. If any required variable is
    missing or no reporter email is available, logs a warning and returns.
    """
    logger.info(
        "[NOTIFY] Issue #%d ('%s') changed: %s → %s | "
        "assignee=%s reporter=%s",
        issue_id,
        issue_title,
        old_status,
        new_status,
        assignee_email or "unassigned",
        reporter_email or "unknown",
    )

    if not reporter_email:
        logger.warning("No reporter email for issue #%d; skipping notification.", issue_id)
        return

    smtp_host = os.environ.get("SMTP_HOST")
    smtp_port_str = os.environ.get("SMTP_PORT")
    smtp_user = os.environ.get("SMTP_USER")
    smtp_pass = os.environ.get("SMTP_PASS")

    if not all([smtp_host, smtp_port_str, smtp_user, smtp_pass]):
        logger.warning(
            "SMTP config incomplete (SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASS); "
            "skipping notification for issue #%d.",
            issue_id,
        )
        return

    try:
        smtp_port = int(smtp_port_str)  # type: ignore[arg-type]
    except ValueError:
        logger.warning("SMTP_PORT '%s' is not a valid integer; skipping notification.", smtp_port_str)
        return

    app_url = os.environ.get("APP_URL", "http://localhost")
    issue_link = f"{app_url}/issues/{issue_id}"

    body = (
        f"The status of issue #{issue_id} has changed.\n\n"
        f"  Title:      {issue_title}\n"
        f"  Old status: {old_status}\n"
        f"  New status: {new_status}\n"
        f"  Link:       {issue_link}\n"
    )

    msg = EmailMessage()
    msg["Subject"] = f"[DevBoard] Issue #{issue_id} status changed: {old_status} → {new_status}"
    msg["From"] = smtp_user
    msg["To"] = reporter_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as smtp:
            smtp.starttls()
            smtp.login(smtp_user, smtp_pass)
            smtp.send_message(msg)
        logger.info("Notification email sent to %s for issue #%d.", reporter_email, issue_id)
    except Exception as exc:
        logger.error(
            "Failed to send notification email for issue #%d: %s",
            issue_id,
            exc,
        )
