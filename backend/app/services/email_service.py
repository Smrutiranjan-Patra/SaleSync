"""Email notifications.

Emails are sent from FastAPI background tasks *after* the order transaction has
committed, using their own DB session. A failed delivery is recorded in
email_logs and never rolls back or blocks the business operation.
"""

import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import EmailLog, EmailStatus, Order, Role, User

logger = logging.getLogger(__name__)


def _deliver(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)


def send_email(to: str, subject: str, body: str, order_id: int | None = None) -> EmailStatus:
    status, error = EmailStatus.SENT, None
    try:
        _deliver(to, subject, body)
    except Exception as exc:  # network, auth, refused recipient...
        logger.warning("Email to %s failed: %s", to, exc)
        status, error = EmailStatus.FAILED, str(exc)[:2000]

    with SessionLocal() as db:
        db.add(EmailLog(recipient=to, subject=subject, body=body, status=status, error=error, order_id=order_id))
        db.commit()
    return status


def _money(value) -> str:
    return f"{settings.currency} {value:,.2f}"


def _order_lines(order: Order) -> str:
    lines = [f"  - {i.product.name} ({i.product.sku}) x {i.quantity} @ {_money(i.unit_price)} = {_money(i.line_total)}" for i in order.items]
    return "\n".join(lines)


def _order_link(order: Order) -> str:
    return f"{settings.frontend_url}/orders/{order.id}"


def notify_approval_required(order_id: int) -> None:
    with SessionLocal() as db:
        order = db.get(Order, order_id)
        if order is None:
            return
        managers = db.scalars(
            select(User).where(User.role == Role.manager, User.is_active.is_(True))
        ).all()
        if not managers:
            # Fall back to admins so a request is never left without a reviewer.
            managers = db.scalars(select(User).where(User.role == Role.admin, User.is_active.is_(True))).all()

        subject = f"[SaleSync] Approval required: order {order.order_number} ({_money(order.total_amount)})"
        body_template = (
            "Hello {name},\n\n"
            f"{order.created_by.full_name} created sales order {order.order_number} for "
            f"{order.customer.name}. Its total of {_money(order.total_amount)} is above the approval "
            f"threshold of {_money(settings.approval_threshold)}, so it needs your approval.\n\n"
            f"Items:\n{_order_lines(order)}\n\n"
            f"Notes: {order.notes or '-'}\n\n"
            f"Review it here: {_order_link(order)}\n\n"
            "The stock for this order is reserved until it is approved, rejected or cancelled.\n\n— SaleSync\n"
        )
        recipients = [(m.email, m.full_name) for m in managers if m.id != order.created_by_id]

    for email, name in recipients:
        send_email(email, subject, body_template.replace("{name}", name, 1), order_id)


def notify_decision(order_id: int) -> None:
    with SessionLocal() as db:
        order = db.get(Order, order_id)
        if order is None or order.approval is None:
            return
        approval = order.approval
        decision = approval.status.value.lower()
        subject = f"[SaleSync] Order {order.order_number} was {decision}"
        body = (
            f"Hello {order.created_by.full_name},\n\n"
            f"Your sales order {order.order_number} for {order.customer.name} "
            f"({_money(order.total_amount)}) was {decision} by "
            f"{approval.decided_by.full_name if approval.decided_by else 'a manager'}.\n\n"
            f"Comment: {approval.comment or '-'}\n"
            f"Order status: {order.status.value}\n\n"
            + (
                "Stock has been deducted and the order is complete.\n"
                if order.status.value == "COMPLETED"
                else "The reserved stock has been released.\n"
            )
            + f"\nView the order: {_order_link(order)}\n\n— SaleSync\n"
        )
        recipient = order.created_by.email

    send_email(recipient, subject, body, order_id)
