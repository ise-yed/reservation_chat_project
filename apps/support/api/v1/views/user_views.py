"""
User-facing support ticket views.
All endpoints require IsAuthenticated (default from settings).
Users can only access their own tickets.
"""
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import StandardResultsSetPagination
from apps.support.enums import TicketStatus
from apps.support.models import SupportTicket
from apps.support.api.v1.serializers.serializers import (
    ChangeStatusSerializer,
    CreateTicketSerializer,
    ReplySerializer,
    SupportTicketDetailSerializer,
    SupportTicketListSerializer,
)
from apps.support.services import (
    add_user_message,
    change_ticket_status,
    close_ticket_by_user,
    create_ticket,
    get_ticket_for_user,
    get_ticket_messages,
    get_user_tickets,
    get_user_unread_count,
)


class UserTicketListCreateView(APIView):
    """
    GET  /api/v1/support/tickets/        — list current user's tickets (paginated, ?status=open|answered|closed)
    POST /api/v1/support/tickets/        — create new ticket {subject, message}
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get("status")
        qs = get_user_tickets(request.user, status=status_filter)
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = SupportTicketListSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = CreateTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = create_ticket(
            user=request.user,
            subject=serializer.validated_data["subject"],
            first_message=serializer.validated_data["message"],
        )
        out = SupportTicketDetailSerializer(ticket, context={"request": request})
        return Response(out.data, status=status.HTTP_201_CREATED)


class UserTicketDetailView(APIView):
    """
    GET /api/v1/support/tickets/{id}/    — ticket detail + messages (only owner)
    Also updates user_last_read_at on every GET.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, ticket_id):
        ticket = get_object_or_404(SupportTicket, id=ticket_id, user=request.user)
        ticket.mark_user_read()
        serializer = SupportTicketDetailSerializer(ticket, context={"request": request})
        return Response(serializer.data)


class UserTicketReplyView(APIView):
    """
    POST /api/v1/support/tickets/{id}/messages/    — user reply {body}
    Reopens closed/answered tickets automatically.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, ticket_id):
        ticket = get_object_or_404(SupportTicket, id=ticket_id, user=request.user)
        serializer = ReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = add_user_message(
            ticket=ticket,
            user=request.user,
            body=serializer.validated_data["body"],
        )
        from apps.support.api.v1.serializers.serializers import SupportTicketMessageSerializer
        return Response(
            SupportTicketMessageSerializer(msg, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class UserTicketStatusView(APIView):
    """
    PATCH /api/v1/support/tickets/{id}/status/    — user can only close their ticket
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, ticket_id):
        ticket = get_object_or_404(SupportTicket, id=ticket_id, user=request.user)
        serializer = ChangeStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        # Users can only close their own tickets
        if new_status != TicketStatus.CLOSED:
            return Response(
                {"message": "Users can only set status to 'closed'.", "error_code": "forbidden_status"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ticket = close_ticket_by_user(ticket=ticket)
        return Response({"id": str(ticket.id), "status": ticket.status})


class UserUnreadCountView(APIView):
    """
    GET /api/v1/support/tickets/unread-count/    — count of tickets with unread admin replies
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        count = get_user_unread_count(request.user)
        return Response({"unread_count": count})
