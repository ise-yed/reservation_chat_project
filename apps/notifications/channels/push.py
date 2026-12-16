import logging
from pathlib import Path

import firebase_admin
from django.conf import settings
from firebase_admin import messaging

from apps.notifications.channels.base import BaseNotificationChannel
from apps.notifications.models import FCMDevice

logger = logging.getLogger(__name__)


def _ensure_firebase_initialized() -> bool:
    if firebase_admin._apps:
        return True

    cred_path = Path(getattr(settings, "FIREBASE_CREDENTIALS_PATH", ""))
    if not cred_path.is_file():
        logger.warning(
            "Firebase credentials file not found at %s. Push notification skipped.",
            cred_path,
        )
        return False

    try:
        cred = firebase_admin.credentials.Certificate(str(cred_path))
        firebase_admin.initialize_app(cred)
        return True
    except Exception as exc:
        logger.error("Failed to initialize Firebase Admin SDK: %s", exc)
        return False


class PushChannel(BaseNotificationChannel):
    """کانال ارسال نوتیفیکیشن موبایل از طریق FCM"""

    def send(self, recipient: str, subject: str, body: str, **kwargs) -> None:
        if not _ensure_firebase_initialized():
            return

        devices = FCMDevice.objects.filter(user_id=recipient, is_active=True)
        if not devices.exists():
            return

        data_payload = kwargs.get("data", {})
        string_data = {str(k): str(v) for k, v in data_payload.items()}

        for device in devices:
            logger.info(
                "PUSH SENT to Device %s | Title: %s | Body: %s",
                device.registration_id,
                subject,
                body,
            )
            try:
                message = messaging.Message(
                    notification=messaging.Notification(title=subject, body=body),
                    data=string_data,
                    token=device.registration_id,
                )
                messaging.send(message)
            except Exception as e:
                logger.error("FCM Error for token %s: %s", device.registration_id, e)

    def validate_recipient(self, recipient: str) -> bool:
        return bool(recipient)
