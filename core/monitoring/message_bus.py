"""
=========================================================
 Message Bus
---------------------------------------------------------
Lưu toàn bộ message giữa các Agent.

Manager
↓

Researcher

↓

Coder

Dashboard chỉ đọc tại đây.

=========================================================
"""

from threading import Lock

from core.monitoring.models import MessageEvent
from core.monitoring.event_bus_1 import event_bus


class MessageBus:

    def __init__(self):

        self._messages = []

        self._lock = Lock()

        event_bus.subscribe(
            "MESSAGE",
            self._on_message
        )

    # =====================================================

    def _on_message(self, event):

        message: MessageEvent = event["message"]

        with self._lock:

            self._messages.append(message)

    # =====================================================

    def send_message(
        self,
        sender,
        receiver,
        content
    ):

        message = MessageEvent(

            sender=sender,

            receiver=receiver,

            content=content

        )

        event_bus.publish(

            "MESSAGE",

            message=message

        )

    # =====================================================

    def get_messages(self):

        with self._lock:

            return list(self._messages)

    # =====================================================

    def get_last(self, count=20):

        with self._lock:

            return self._messages[-count:]

    # =====================================================

    def clear(self):

        with self._lock:

            self._messages.clear()


# =========================================================

message_bus = MessageBus()