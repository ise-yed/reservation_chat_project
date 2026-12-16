import factory

from apps.support.enums import SenderRole, TicketStatus
from apps.support.models import SupportTicket, SupportTicketMessage
from apps.users.tests.factories import UserFactory


class SupportTicketFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SupportTicket

    user = factory.SubFactory(UserFactory, role="customer")
    subject = factory.Faker("sentence", nb_words=5)
    status = TicketStatus.OPEN


class SupportTicketMessageFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SupportTicketMessage

    ticket = factory.SubFactory(SupportTicketFactory)
    sender = factory.SelfAttribute("ticket.user")
    sender_role = SenderRole.USER
    body = factory.Faker("paragraph")
