from django.db import models


class TicketStatus(models.TextChoices):
    OPEN = "open", "Open"
    ANSWERED = "answered", "Answered"
    CLOSED = "closed", "Closed"


class SenderRole(models.TextChoices):
    USER = "user", "User"
    ADMIN = "admin", "Admin"
