"""
Comprehensive tests for the Support Ticket feature.

Tests cover:
- Create ticket (authenticated, creates ticket + first message)
- List own tickets (pagination, status filter)
- User cannot access another user's ticket
- User cannot call admin endpoints
- Admin can list / reply / change status
- Unread counts (user and admin)
- Validation errors (empty body, empty subject)
- Reopen on user message when ticket is CLOSED/ANSWERED
"""
import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.support.enums import SenderRole, TicketStatus
from apps.support.models import SupportTicket, SupportTicketMessage
from apps.support.tests.factories import SupportTicketFactory, SupportTicketMessageFactory
from apps.users.enums import UserRoles
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


# ── Helpers ───────────────────────────────────────────────────────────────────

def auth_client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def make_admin():
    return UserFactory(role=UserRoles.SUPER_ADMIN, is_staff=True)


def make_staff():
    return UserFactory(role=UserRoles.STAFF)


def make_customer():
    return UserFactory(role=UserRoles.CUSTOMER)


# ── Create Ticket ─────────────────────────────────────────────────────────────

class TestCreateTicket:
    def test_create_ticket_success(self):
        user = make_customer()
        c = auth_client(user)
        url = reverse("support:user-ticket-list-create")
        payload = {"subject": "Cannot login", "message": "My account is locked."}
        resp = c.post(url, data=payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["subject"] == "Cannot login"
        assert resp.data["status"] == TicketStatus.OPEN
        # First message created
        ticket = SupportTicket.objects.get(id=resp.data["id"])
        assert ticket.messages.count() == 1
        msg = ticket.messages.first()
        assert msg.sender_role == SenderRole.USER
        assert msg.body == "My account is locked."

    def test_create_ticket_missing_subject(self):
        user = make_customer()
        c = auth_client(user)
        url = reverse("support:user-ticket-list-create")
        resp = c.post(url, data={"message": "help"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_ticket_missing_message(self):
        user = make_customer()
        c = auth_client(user)
        url = reverse("support:user-ticket-list-create")
        resp = c.post(url, data={"subject": "Subject only"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_ticket_empty_body_validation(self):
        user = make_customer()
        c = auth_client(user)
        url = reverse("support:user-ticket-list-create")
        resp = c.post(url, data={"subject": "s", "message": ""}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_ticket_unauthenticated(self):
        url = reverse("support:user-ticket-list-create")
        resp = APIClient().post(url, data={"subject": "s", "message": "m"}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ── List Tickets ──────────────────────────────────────────────────────────────

class TestListTickets:
    def test_user_sees_only_own_tickets(self):
        user1 = make_customer()
        user2 = make_customer()
        SupportTicketFactory(user=user1)
        SupportTicketFactory(user=user1)
        SupportTicketFactory(user=user2)

        c = auth_client(user1)
        url = reverse("support:user-ticket-list-create")
        resp = c.get(url)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 2

    def test_list_filter_by_status(self):
        user = make_customer()
        SupportTicketFactory(user=user, status=TicketStatus.OPEN)
        SupportTicketFactory(user=user, status=TicketStatus.CLOSED)

        c = auth_client(user)
        url = reverse("support:user-ticket-list-create")
        resp = c.get(url, {"status": "open"})
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["status"] == TicketStatus.OPEN


# ── Ticket Detail ─────────────────────────────────────────────────────────────

class TestTicketDetail:
    def test_user_can_view_own_ticket(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user)
        SupportTicketMessageFactory(ticket=ticket, sender=user, sender_role=SenderRole.USER)

        c = auth_client(user)
        url = reverse("support:user-ticket-detail", kwargs={"ticket_id": ticket.id})
        resp = c.get(url)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["id"] == str(ticket.id)
        assert len(resp.data["messages"]) == 1

    def test_user_cannot_access_other_user_ticket(self):
        owner = make_customer()
        other = make_customer()
        ticket = SupportTicketFactory(user=owner)

        c = auth_client(other)
        url = reverse("support:user-ticket-detail", kwargs={"ticket_id": ticket.id})
        resp = c.get(url)
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_detail_marks_user_last_read(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user, user_last_read_at=None)

        c = auth_client(user)
        url = reverse("support:user-ticket-detail", kwargs={"ticket_id": ticket.id})
        c.get(url)
        ticket.refresh_from_db()
        assert ticket.user_last_read_at is not None


# ── User Reply ────────────────────────────────────────────────────────────────

class TestUserReply:
    def test_user_can_reply_to_open_ticket(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user, status=TicketStatus.OPEN)
        c = auth_client(user)
        url = reverse("support:user-ticket-reply", kwargs={"ticket_id": ticket.id})
        resp = c.post(url, data={"body": "Here is more info."}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["sender_role"] == SenderRole.USER

    def test_user_reply_reopens_answered_ticket(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user, status=TicketStatus.ANSWERED)
        c = auth_client(user)
        url = reverse("support:user-ticket-reply", kwargs={"ticket_id": ticket.id})
        resp = c.post(url, data={"body": "Still need help."}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        ticket.refresh_from_db()
        assert ticket.status == TicketStatus.OPEN

    def test_user_reply_reopens_closed_ticket(self):
        """Reopen policy: user replying on CLOSED ticket reopens it to OPEN."""
        user = make_customer()
        ticket = SupportTicketFactory(user=user, status=TicketStatus.CLOSED)
        c = auth_client(user)
        url = reverse("support:user-ticket-reply", kwargs={"ticket_id": ticket.id})
        resp = c.post(url, data={"body": "New issue."}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        ticket.refresh_from_db()
        assert ticket.status == TicketStatus.OPEN

    def test_user_reply_empty_body_rejected(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user)
        c = auth_client(user)
        url = reverse("support:user-ticket-reply", kwargs={"ticket_id": ticket.id})
        resp = c.post(url, data={"body": ""}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_user_cannot_reply_to_other_users_ticket(self):
        owner = make_customer()
        other = make_customer()
        ticket = SupportTicketFactory(user=owner)
        c = auth_client(other)
        url = reverse("support:user-ticket-reply", kwargs={"ticket_id": ticket.id})
        resp = c.post(url, data={"body": "Hacking attempt"}, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND


# ── Close Ticket (User) ───────────────────────────────────────────────────────

class TestUserCloseTicket:
    def test_user_can_close_ticket(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user, status=TicketStatus.OPEN)
        c = auth_client(user)
        url = reverse("support:user-ticket-status", kwargs={"ticket_id": ticket.id})
        resp = c.patch(url, data={"status": "closed"}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        ticket.refresh_from_db()
        assert ticket.status == TicketStatus.CLOSED

    def test_user_cannot_set_status_to_answered(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user, status=TicketStatus.OPEN)
        c = auth_client(user)
        url = reverse("support:user-ticket-status", kwargs={"ticket_id": ticket.id})
        resp = c.patch(url, data={"status": "answered"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_user_cannot_set_invalid_status(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user)
        c = auth_client(user)
        url = reverse("support:user-ticket-status", kwargs={"ticket_id": ticket.id})
        resp = c.patch(url, data={"status": "invalid_status"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ── Admin Cannot Be Accessed by Regular Users ─────────────────────────────────

class TestAdminEndpointsProtected:
    def test_customer_cannot_list_all_tickets(self):
        user = make_customer()
        c = auth_client(user)
        url = reverse("admin-support-ticket-list")
        resp = c.get(url)
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_provider_cannot_list_all_tickets(self):
        user = UserFactory(role=UserRoles.PROVIDER)
        c = auth_client(user)
        url = reverse("admin-support-ticket-list")
        resp = c.get(url)
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_unauthenticated_cannot_access_admin(self):
        url = reverse("admin-support-ticket-list")
        resp = APIClient().get(url)
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ── Admin List / Reply / Status ───────────────────────────────────────────────

class TestAdminTicketManagement:
    def test_admin_can_list_all_tickets(self):
        user1 = make_customer()
        user2 = make_customer()
        SupportTicketFactory(user=user1)
        SupportTicketFactory(user=user2)
        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-ticket-list")
        resp = c.get(url)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 2

    def test_staff_can_list_all_tickets(self):
        SupportTicketFactory()
        staff = make_staff()
        c = auth_client(staff)
        url = reverse("admin-support-ticket-list")
        resp = c.get(url)
        assert resp.status_code == status.HTTP_200_OK

    def test_admin_can_filter_by_status(self):
        SupportTicketFactory(status=TicketStatus.OPEN)
        SupportTicketFactory(status=TicketStatus.CLOSED)
        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-ticket-list")
        resp = c.get(url, {"status": "closed"})
        assert resp.data["count"] == 1

    def test_admin_can_search_by_subject(self):
        SupportTicketFactory(subject="Payment issue today")
        SupportTicketFactory(subject="Login problem")
        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-ticket-list")
        resp = c.get(url, {"search": "Payment"})
        assert resp.data["count"] == 1

    def test_admin_can_view_ticket_detail(self):
        ticket = SupportTicketFactory()
        SupportTicketMessageFactory(ticket=ticket)
        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-ticket-detail", kwargs={"ticket_id": ticket.id})
        resp = c.get(url)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["id"] == str(ticket.id)
        assert len(resp.data["messages"]) == 1

    def test_admin_reply_sets_status_answered(self):
        ticket = SupportTicketFactory(status=TicketStatus.OPEN)
        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-ticket-reply", kwargs={"ticket_id": ticket.id})
        resp = c.post(url, data={"body": "We are looking into it."}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        ticket.refresh_from_db()
        assert ticket.status == TicketStatus.ANSWERED
        assert resp.data["sender_role"] == SenderRole.ADMIN

    def test_admin_can_change_status_to_closed(self):
        ticket = SupportTicketFactory(status=TicketStatus.OPEN)
        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-ticket-status", kwargs={"ticket_id": ticket.id})
        resp = c.patch(url, data={"status": "closed"}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        ticket.refresh_from_db()
        assert ticket.status == TicketStatus.CLOSED

    def test_admin_detail_marks_admin_last_read(self):
        ticket = SupportTicketFactory(admin_last_read_at=None)
        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-ticket-detail", kwargs={"ticket_id": ticket.id})
        c.get(url)
        ticket.refresh_from_db()
        assert ticket.admin_last_read_at is not None


# ── Unread Counts ─────────────────────────────────────────────────────────────

class TestUnreadCounts:
    def test_user_unread_count_increases_after_admin_reply(self):
        from django.utils import timezone
        user = make_customer()
        ticket = SupportTicketFactory(user=user, user_last_read_at=None)
        admin = make_admin()

        # Admin replies
        SupportTicketMessageFactory(
            ticket=ticket,
            sender=admin,
            sender_role=SenderRole.ADMIN,
            body="Your issue is resolved.",
        )

        c = auth_client(user)
        url = reverse("support:user-unread-count")
        resp = c.get(url)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["unread_count"] == 1

    def test_user_unread_count_zero_after_reading(self):
        from django.utils import timezone
        user = make_customer()
        ticket = SupportTicketFactory(user=user)
        admin = make_admin()
        SupportTicketMessageFactory(
            ticket=ticket,
            sender=admin,
            sender_role=SenderRole.ADMIN,
        )

        # Mark read (simulated by GET ticket detail)
        c = auth_client(user)
        detail_url = reverse("support:user-ticket-detail", kwargs={"ticket_id": ticket.id})
        c.get(detail_url)  # marks user_last_read_at = now

        # Admin message was before now, so unread_count = 0
        url = reverse("support:user-unread-count")
        resp = c.get(url)
        assert resp.data["unread_count"] == 0

    def test_admin_unread_count(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user, admin_last_read_at=None)
        SupportTicketMessageFactory(
            ticket=ticket,
            sender=user,
            sender_role=SenderRole.USER,
        )

        admin = make_admin()
        c = auth_client(admin)
        url = reverse("admin-support-unread-count")
        resp = c.get(url)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["unread_count"] >= 1

    def test_admin_unread_count_zero_after_reading(self):
        user = make_customer()
        ticket = SupportTicketFactory(user=user)
        SupportTicketMessageFactory(
            ticket=ticket,
            sender=user,
            sender_role=SenderRole.USER,
        )

        admin = make_admin()
        c = auth_client(admin)
        # Read the ticket (marks admin_last_read_at)
        detail_url = reverse("admin-support-ticket-detail", kwargs={"ticket_id": ticket.id})
        c.get(detail_url)

        url = reverse("admin-support-unread-count")
        resp = c.get(url)
        assert resp.data["unread_count"] == 0
