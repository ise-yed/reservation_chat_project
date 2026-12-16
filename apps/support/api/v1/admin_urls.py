from django.urls import path

from apps.support.api.v1.views.admin_views import (
    AdminTicketDetailView,
    AdminTicketListView,
    AdminTicketReplyView,
    AdminTicketStatusView,
    AdminUnreadCountView,
)

urlpatterns = [
    # unread-count MUST be before <uuid:ticket_id>
    path("support/tickets/unread-count/", AdminUnreadCountView.as_view(), name="admin-support-unread-count"),
    path("support/tickets/", AdminTicketListView.as_view(), name="admin-support-ticket-list"),
    path("support/tickets/<uuid:ticket_id>/", AdminTicketDetailView.as_view(), name="admin-support-ticket-detail"),
    path("support/tickets/<uuid:ticket_id>/messages/", AdminTicketReplyView.as_view(), name="admin-support-ticket-reply"),
    path("support/tickets/<uuid:ticket_id>/status/", AdminTicketStatusView.as_view(), name="admin-support-ticket-status"),
]
