"""
Admin-only support ticket views.
All endpoints require IsAdminUser (staff / org_admin / super_admin).
"""
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsAdminUser
from apps.support.models import SupportTicket
from apps.support.api.v1.serializers.serializers import (
    ChangeStatusSerializer,
    ReplySerializer,
    SupportTicketDetailSerializer,
    SupportTicketListSerializer,
    SupportTicketMessageSerializer,
)
from apps.support.services import (
    add_admin_message,
    change_ticket_status,
    get_admin_unread_count,
    get_all_tickets,
    get_ticket_for_admin,
)


class AdminTicketListView(APIView):
    """
    GET /api/v1/admin/support/tickets/
    Query params: status, search (subject / user email), page, page_size
    """
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def get(self, request):
        status_filter = request.query_params.get("status")
        search = request.query_params.get("search")
        qs = get_all_tickets(status=status_filter, search=search)
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = SupportTicketListSerializer(
            page,
            many=True,
            context={"request": request, "is_admin_view": True},
        )
        return paginator.get_paginated_response(serializer.data)


class AdminTicketDetailView(APIView):
    """
    GET /api/v1/admin/support/tickets/{id}/
    Also marks admin_last_read_at on every fetch.
    """
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def get(self, request, ticket_id):
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        ticket.mark_admin_read()
        serializer = SupportTicketDetailSerializer(ticket, context={"request": request})
        return Response(serializer.data)


class AdminTicketReplyView(APIView):
    """
    POST /api/v1/admin/support/tickets/{id}/messages/
    Admin replies {body}. Status → ANSWERED automatically.
    """
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def post(self, request, ticket_id):
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        serializer = ReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = add_admin_message(
            ticket=ticket,
            admin_user=request.user,
            body=serializer.validated_data["body"],
        )
        return Response(
            SupportTicketMessageSerializer(msg, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class AdminTicketStatusView(APIView):
    """
    PATCH /api/v1/admin/support/tickets/{id}/status/
    Admin changes status freely {status: open|answered|closed}.
    """
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def patch(self, request, ticket_id):
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        serializer = ChangeStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = change_ticket_status(
            ticket=ticket,
            new_status=serializer.validated_data["status"],
        )
        return Response({"id": str(ticket.id), "status": ticket.status})


class AdminUnreadCountView(APIView):
    """
    GET /api/v1/admin/support/tickets/unread-count/
    Count of tickets with unread user messages.
    """
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def get(self, request):
        count = get_admin_unread_count()
        return Response({"unread_count": count})
