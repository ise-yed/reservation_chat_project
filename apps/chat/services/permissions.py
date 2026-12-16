from django.utils import timezone

from apps.appointments.enums import AppointmentStatus
from apps.appointments.models import Appointment
from apps.offerings.enums import VisitMode


def can_send_message(*, conversation, user) -> bool:
    """
    Check if a user is allowed to send a message in the given conversation.
    Implements Phase 7 V4 logic.
    """
    if user == conversation.provider:
        return True

    if user != conversation.customer:
        return False

    now = timezone.now()

    has_active_appointment = Appointment.objects.filter(
        customer=user,
        provider__user=conversation.provider,
        visit_mode=VisitMode.ONLINE_CHAT,
        status=AppointmentStatus.CONFIRMED,
        start_at__lte=now,
        end_at__gt=now,  # انتهای بازه انحصاری است
    ).exists()

    return has_active_appointment
