from rest_framework import serializers

from apps.support.enums import SenderRole, TicketStatus
from apps.support.models import SupportTicket, SupportTicketMessage
from apps.users.api.v1.serializers.users import UserReadSerializer


class SupportTicketMessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_email = serializers.CharField(source="sender.email", read_only=True)
    sender_name = serializers.SerializerMethodField()

    class Meta:
        model = SupportTicketMessage
        fields = (
            "id",
            "sender_id",
            "sender_email",
            "sender_name",
            "sender_role",
            "body",
            "created_at",
        )

    def get_sender_name(self, obj) -> str:
        return obj.sender.full_name or obj.sender.email


class SupportTicketListSerializer(serializers.ModelSerializer):
    """Used in list views — no messages embedded."""
    user = UserReadSerializer(read_only=True)
    unread = serializers.SerializerMethodField()

    class Meta:
        model = SupportTicket
        fields = (
            "id",
            "user",
            "subject",
            "status",
            "unread",
            "created_at",
            "updated_at",
        )

    def get_unread(self, obj) -> bool:
        """
        User view: True when there's an admin message after user_last_read_at.
        Admin view: True when there's a user message after admin_last_read_at.
        """
        if self.context.get("is_admin_view"):
            last_user = (
                obj.messages.filter(sender_role=SenderRole.USER)
                .order_by("-created_at")
                .first()
            )
            if last_user is None:
                return False
            if obj.admin_last_read_at is None:
                return True
            return last_user.created_at > obj.admin_last_read_at

        last_admin = (
            obj.messages.filter(sender_role=SenderRole.ADMIN)
            .order_by("-created_at")
            .first()
        )
        if last_admin is None:
            return False
        if obj.user_last_read_at is None:
            return True
        return last_admin.created_at > obj.user_last_read_at



class SupportTicketDetailSerializer(serializers.ModelSerializer):
    """Used in detail views — includes messages."""
    user = UserReadSerializer(read_only=True)
    messages = SupportTicketMessageSerializer(many=True, read_only=True)

    class Meta:
        model = SupportTicket
        fields = (
            "id",
            "user",
            "subject",
            "status",
            "messages",
            "user_last_read_at",
            "admin_last_read_at",
            "created_at",
            "updated_at",
        )


class CreateTicketSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=255, min_length=3)
    message = serializers.CharField(max_length=5000, min_length=1)

    def validate_subject(self, value):
        return value.strip()

    def validate_message(self, value):
        return value.strip()


class ReplySerializer(serializers.Serializer):
    body = serializers.CharField(max_length=5000, min_length=1)

    def validate_body(self, value):
        return value.strip()


class ChangeStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=TicketStatus.choices)
