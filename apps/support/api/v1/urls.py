from django.urls import path

from apps.support.api.v1.views.user_views import (
    UserTicketDetailView,
    UserTicketListCreateView,
    UserTicketReplyView,
    UserTicketStatusView,
    UserUnreadCountView,
)

app_name = "support"

urlpatterns = [
    # Note: unread-count MUST come before <uuid:ticket_id> to avoid route conflict
    path("tickets/unread-count/", UserUnreadCountView.as_view(), name="user-unread-count"),
    path("tickets/", UserTicketListCreateView.as_view(), name="user-ticket-list-create"),
    path("tickets/<uuid:ticket_id>/", UserTicketDetailView.as_view(), name="user-ticket-detail"),
    path("tickets/<uuid:ticket_id>/messages/", UserTicketReplyView.as_view(), name="user-ticket-reply"),
    path("tickets/<uuid:ticket_id>/status/", UserTicketStatusView.as_view(), name="user-ticket-status"),
]
