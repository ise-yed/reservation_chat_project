from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import BaseModel
from apps.support.enums import SenderRole, TicketStatus


class SupportTicket(BaseModel):
    """
    One support ticket per user request.
    - status transitions: OPEN → ANSWERED (admin replied) → OPEN (user replied on answered) → CLOSED
    - Reopen rule: if a user sends a message on a CLOSED ticket, it reopens to OPEN automatically.
    - user_last_read_at / admin_last_read_at are updated whenever the respective party fetches the detail.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="support_tickets",
        db_index=True,
    )
    subject = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20,
        choices=TicketStatus.choices,
        default=TicketStatus.OPEN,
        db_index=True,
    )
    user_last_read_at = models.DateTimeField(null=True, blank=True, db_index=True)
    admin_last_read_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "support_tickets"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["status", "-updated_at"]),
        ]

    def __str__(self) -> str:
        return f"Ticket #{self.id} — {self.subject} [{self.status}]"

    def mark_user_read(self) -> None:
        self.user_last_read_at = timezone.now()
        self.save(update_fields=["user_last_read_at"])

    def mark_admin_read(self) -> None:
        self.admin_last_read_at = timezone.now()
        self.save(update_fields=["admin_last_read_at"])


class SupportTicketMessage(BaseModel):
    """A single message in a support ticket thread."""

    ticket = models.ForeignKey(
        SupportTicket,
        on_delete=models.CASCADE,
        related_name="messages",
        db_index=True,
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="support_messages",
    )
    sender_role = models.CharField(
        max_length=10,
        choices=SenderRole.choices,
    )
    body = models.TextField(max_length=5000)

    class Meta:
        db_table = "support_ticket_messages"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["ticket", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"Message on Ticket#{self.ticket_id} by {self.sender_role}"
