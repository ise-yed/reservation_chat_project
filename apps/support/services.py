from __future__ import annotations

from django.utils import timezone

from apps.support.enums import SenderRole, TicketStatus
from apps.support.models import SupportTicket, SupportTicketMessage


# ── Selectors ──────────────────────────────────────────────────────────────────

def get_user_tickets(user, *, status: str | None = None):
    """Return all tickets belonging to `user`, newest first."""
    qs = SupportTicket.objects.filter(user=user).select_related("user")
    if status:
        qs = qs.filter(status=status)
    return qs


def get_ticket_for_user(ticket_id, user) -> SupportTicket:
    """Get a ticket that belongs to the given user (raises 404-compatible DoesNotExist)."""
    return SupportTicket.objects.select_related("user").get(id=ticket_id, user=user)


def get_ticket_for_admin(ticket_id) -> SupportTicket:
    """Get any ticket for admin view."""
    return SupportTicket.objects.select_related("user").get(id=ticket_id)


def get_all_tickets(*, status: str | None = None, search: str | None = None):
    """Admin: list all tickets with optional filters."""
    qs = SupportTicket.objects.select_related("user").all()
    if status:
        qs = qs.filter(status=status)
    if search:
        qs = qs.filter(subject__icontains=search) | qs.filter(user__email__icontains=search)
    return qs.distinct()


def get_ticket_messages(ticket: SupportTicket):
    """Return all messages for a ticket in chronological order."""
    return ticket.messages.select_related("sender").all()


def get_user_unread_count(user) -> int:
    """
    Count of tickets where the latest ADMIN message was posted
    after user_last_read_at (i.e. user hasn't seen admin's reply yet).
    """
    from django.db.models import OuterRef, Subquery, Max

    # Latest admin message created_at per ticket that belongs to user
    latest_admin_msg = (
        SupportTicketMessage.objects.filter(
            ticket=OuterRef("pk"),
            sender_role=SenderRole.ADMIN,
        )
        .order_by("-created_at")
        .values("created_at")[:1]
    )

    tickets = SupportTicket.objects.filter(user=user).annotate(
        latest_admin_at=Subquery(latest_admin_msg)
    )

    count = 0
    for t in tickets:
        if t.latest_admin_at is None:
            continue
        if t.user_last_read_at is None or t.latest_admin_at > t.user_last_read_at:
            count += 1
    return count


def get_admin_unread_count() -> int:
    """
    Count of tickets where the latest USER message was posted
    after admin_last_read_at.
    """
    from django.db.models import OuterRef, Subquery

    latest_user_msg = (
        SupportTicketMessage.objects.filter(
            ticket=OuterRef("pk"),
            sender_role=SenderRole.USER,
        )
        .order_by("-created_at")
        .values("created_at")[:1]
    )

    tickets = SupportTicket.objects.annotate(
        latest_user_at=Subquery(latest_user_msg)
    )

    count = 0
    for t in tickets:
        if t.latest_user_at is None:
            continue
        if t.admin_last_read_at is None or t.latest_user_at > t.admin_last_read_at:
            count += 1
    return count


# ── Services ───────────────────────────────────────────────────────────────────

def create_ticket(*, user, subject: str, first_message: str) -> SupportTicket:
    """Create a new support ticket with the user's first message."""
    ticket = SupportTicket.objects.create(
        user=user,
        subject=subject.strip(),
        status=TicketStatus.OPEN,
        user_last_read_at=timezone.now(),  # creator has already read it
    )
    SupportTicketMessage.objects.create(
        ticket=ticket,
        sender=user,
        sender_role=SenderRole.USER,
        body=first_message.strip(),
    )
    return ticket


def add_user_message(*, ticket: SupportTicket, user, body: str) -> SupportTicketMessage:
    """
    User replies to a ticket.
    - If ticket is ANSWERED → reopen to OPEN.
    - If ticket is CLOSED → reopen to OPEN (reopen policy: allow).
    """
    if ticket.status in (TicketStatus.ANSWERED, TicketStatus.CLOSED):
        ticket.status = TicketStatus.OPEN
        ticket.save(update_fields=["status", "updated_at"])

    msg = SupportTicketMessage.objects.create(
        ticket=ticket,
        sender=user,
        sender_role=SenderRole.USER,
        body=body.strip(),
    )
    ticket.user_last_read_at = timezone.now()
    ticket.save(update_fields=["user_last_read_at", "updated_at"])
    return msg


def add_admin_message(*, ticket: SupportTicket, admin_user, body: str) -> SupportTicketMessage:
    """Admin replies → status becomes ANSWERED, admin_last_read_at updated."""
    msg = SupportTicketMessage.objects.create(
        ticket=ticket,
        sender=admin_user,
        sender_role=SenderRole.ADMIN,
        body=body.strip(),
    )
    ticket.status = TicketStatus.ANSWERED
    ticket.admin_last_read_at = timezone.now()
    ticket.save(update_fields=["status", "admin_last_read_at", "updated_at"])
    return msg


def change_ticket_status(*, ticket: SupportTicket, new_status: str) -> SupportTicket:
    """Change ticket status (admin only)."""
    ticket.status = new_status
    ticket.save(update_fields=["status", "updated_at"])
    return ticket


def close_ticket_by_user(*, ticket: SupportTicket) -> SupportTicket:
    """User closes their own ticket."""
    ticket.status = TicketStatus.CLOSED
    ticket.save(update_fields=["status", "updated_at"])
    return ticket
