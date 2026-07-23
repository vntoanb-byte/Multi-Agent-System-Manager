"""
=========================================================
 Event Bus
---------------------------------------------------------
 Trung tâm phát sự kiện của toàn bộ AI Studio.

 Mọi Agent, Tool, LLM...
 đều publish Event tại đây.

 Dashboard chỉ cần subscribe.

 -- Bổ sung --
 - Wildcard subscribe ("*"): 1 listener đăng ký "*" sẽ nhận
   được TẤT CẢ event, không cần biết trước tên event.
 - EventRecorder: một listener wildcard có sẵn, tự lưu lại
   toàn bộ event đã phát ra để quan sát / debug / export.
=========================================================
"""

from collections import defaultdict
from threading import Lock
from datetime import datetime

WILDCARD = "*"


class EventBus:

    def __init__(self):
        self._listeners = defaultdict(list)
        self._lock = Lock()

    # -----------------------------------------------------

    def subscribe(self, event_name, callback):
        """
        Đăng ký lắng nghe event.

        event_name:
            AGENT_START
            AGENT_STATUS
            TOOL_START
            MESSAGE
            ...
            "*"   -> lắng nghe TẤT CẢ event (wildcard)

        callback(event)
        """

        with self._lock:
            self._listeners[event_name].append(callback)

    # -----------------------------------------------------

    def subscribe_all(self, callback):
        """
        Shortcut: đăng ký lắng nghe TẤT CẢ event, không cần
        biết trước tên event_name. Tương đương subscribe("*", callback).

        Dùng khi muốn quan sát toàn bộ dữ liệu chạy qua bus
        (logging, dashboard, debug, ghi lại lịch sử...).
        """

        self.subscribe(WILDCARD, callback)

    # -----------------------------------------------------

    def unsubscribe(self, event_name, callback):

        with self._lock:

            if callback in self._listeners[event_name]:

                self._listeners[event_name].remove(callback)

    # -----------------------------------------------------

    def publish(self, event_name, **payload):
        """
        Phát event tới toàn bộ listener đã đăng ký đúng
        event_name, CỘNG với toàn bộ listener wildcard ("*").
        """

        event = {
            "event": event_name,
            "timestamp": datetime.now(),
            **payload
        }

        with self._lock:
            # listener đăng ký đúng tên + listener wildcard
            listeners = list(self._listeners.get(event_name, []))
            if event_name != WILDCARD:
                listeners += list(self._listeners.get(WILDCARD, []))

        for listener in listeners:

            try:

                listener(event)

            except Exception as ex:

                print(f"[EventBus] Listener Error : {ex}")

    # -----------------------------------------------------

    def clear(self):

        with self._lock:

            self._listeners.clear()


# =========================================================

event_bus = EventBus()


# =========================================================
#  EventRecorder
# ---------------------------------------------------------
#  Một observer dựng sẵn: subscribe "*" và lưu lại mọi event
#  đã phát ra, để bạn "quan sát hết" mà không cần biết trước
#  danh sách tên event. Khi viết thêm file mới (agent, tool,
#  llm...), chỉ cần publish qua event_bus như bình thường,
#  EventRecorder sẽ tự động thấy hết, không cần sửa gì thêm.
# =========================================================

class EventRecorder:

    def __init__(self, bus: EventBus = event_bus, max_history: int | None = None):
        """
        bus: EventBus muốn theo dõi (mặc định là bus toàn cục)
        max_history: giới hạn số event lưu lại (None = không giới hạn)
        """
        self.bus = bus
        self.max_history = max_history
        self.history: list[dict] = []
        self.bus.subscribe_all(self._on_event)

    def _on_event(self, event: dict):
        self.history.append(event)
        if self.max_history is not None and len(self.history) > self.max_history:
            self.history.pop(0)

    # -------------------- tiện ích quan sát --------------------

    def all(self) -> list[dict]:
        """Trả về toàn bộ event đã ghi nhận, theo thứ tự thời gian."""
        return self.history

    def by_name(self, event_name: str) -> list[dict]:
        """Lọc lại các event theo đúng tên (vd 'AGENT_START')."""
        return [e for e in self.history if e.get("event") == event_name]

    def event_names(self) -> set[str]:
        """Danh sách các tên event đã từng xuất hiện (để biết hệ thống đang phát ra những gì)."""
        return {e.get("event") for e in self.history}

    def print_stream(self):
        """In toàn bộ event đã ghi nhận ra console, dạng dễ đọc."""
        for e in self.history:
            ts = e.get("timestamp")
            name = e.get("event")
            payload = {k: v for k, v in e.items() if k not in ("event", "timestamp")}
            print(f"[{ts}] {name} -> {payload}")

    def clear(self):
        self.history.clear()


# Recorder mặc định, dùng ngay để quan sát toàn bộ hệ thống:
#   from event_bus import event_bus, recorder
#   recorder.print_stream()   # xem lại toàn bộ event đã xảy ra
#   recorder.event_names()    # xem hệ thống đang có những loại event nào
recorder = EventRecorder()  