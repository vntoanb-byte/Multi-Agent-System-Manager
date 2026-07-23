# core/monitoring/crewai_bridge.py
# ============================================================
#  CREWAI EVENT BRIDGE
# ------------------------------------------------------------
#  Kết nối EVENT BUS THẬT của thư viện CrewAI
#  (nằm trong venv: crewai/events/... hoặc crewai/utilities/events/...
#   tuỳ version bạn đang cài) sang event_bus NỘI BỘ (event_bus_1.py)
#  mà agent_monitor.py và telemetry_bridge.py ĐANG lắng nghe sẵn.
#
#  Vì sao làm theo cách này thay vì sửa trực tiếp telemetry_bridge.py?
#  → telemetry_bridge.py hiện đang subscribe đúng các string event
#    (AGENT_CREATED, AGENT_STATUS, AGENT_FINISHED, LLM_CALL, ...)
#    và forward đúng API table_view.py (upsert_agent, push_event...).
#    Nếu import thẳng "events" của CrewAI vào telemetry_bridge.py,
#    2 hệ thống pub/sub (của CrewAI và của bạn) sẽ bị trộn lẫn,
#    dễ vỡ khi CrewAI đổi tên class giữa các version.
#  → Bridge này đứng GIỮA: nó đọc event thật của CrewAI, "dịch"
#    sang đúng format event_bus_1 đang dùng, rồi publish lại.
#    => agent_monitor.py, telemetry_bridge.py, table_view.py
#       KHÔNG cần sửa gì cả, vẫn hoạt động y như cũ nhưng giờ
#       nhận dữ liệu THẬT từ CrewAI thay vì không nhận gì.
#
#  LƯU Ý QUAN TRỌNG:
#  Tôi không truy cập được venv thật của bạn
#  (C:\Users\toanl\AI_KETNOI\venv\Lib\site-packages\crewai\events)
#  nên phần import bên dưới thử LẦN LƯỢT vài đường dẫn phổ biến
#  giữa các version CrewAI. Nếu is_available() trả về False, hoặc
#  console báo "Không tìm thấy event bus thật của CrewAI", hãy gửi
#  cho tôi nội dung file event_bus.py + base_events.py trong thư mục
#  events đó để tôi chỉnh lại đường dẫn import cho chính xác.
# ============================================================

import importlib
import inspect
import logging

from core.monitoring.event_bus_1 import event_bus

logger = logging.getLogger(__name__)

# ── Dò tìm event bus thật của CrewAI qua nhiều path khả dĩ ─────
_crewai_bus = None
_crewai_base_event = None
_crewai_event_types = None

# Cấu trúc thư mục thật đã xác nhận (venv của bạn):
#   crewai/events/event_bus.py, base_events.py, event_types.py,
#   crewai/events/types/  (package)
_CANDIDATE_PATHS = [
    # (module chứa bus, module chứa BaseEvent, module chứa các Event con)
    ("crewai.events.event_bus", "crewai.events.base_events", "crewai.events.types"),
    ("crewai.events.event_bus", "crewai.events.base_events", "crewai.events.event_types"),
    ("crewai.utilities.events.crewai_event_bus", "crewai.utilities.events.base_events", "crewai.utilities.events"),
    ("crewai.utilities.events", "crewai.utilities.events.base_events", "crewai.utilities.events"),
]

_best_class_count = -1
for _mod_bus, _mod_base, _mod_types in _CANDIDATE_PATHS:
    try:
        bus_mod = importlib.import_module(_mod_bus)
        base_mod = importlib.import_module(_mod_base)
        types_mod = importlib.import_module(_mod_types)

        candidate_bus = (getattr(bus_mod, "crewai_event_bus", None)
                          or getattr(bus_mod, "event_bus", None))
        candidate_base = getattr(base_mod, "BaseEvent", None)

        if candidate_bus is None or candidate_base is None:
            continue

        # Đếm thử số class Event tìm được trong module types này — ưu tiên
        # nguồn nào "vét" được nhiều class hơn (vì có cả types/ package lẫn
        # event_types.py, module nào re-export đủ hơn thì dùng module đó).
        n_classes = sum(
            1 for _, obj in inspect.getmembers(types_mod)
            if inspect.isclass(obj) and issubclass(obj, candidate_base) and obj is not candidate_base
        )

        if n_classes > _best_class_count:
            _best_class_count = n_classes
            _crewai_bus = candidate_bus
            _crewai_base_event = candidate_base
            _crewai_event_types = types_mod
    except Exception:
        continue


_agent_id_cache = {}  # id(python-object) -> "A001", "A002"... (id ổn định cho mỗi agent)


def _stable_agent_id(agent_obj) -> str:
    if agent_obj is None:
        return "unknown"
    key = id(agent_obj)
    if key not in _agent_id_cache:
        _agent_id_cache[key] = f"A{len(_agent_id_cache) + 1:03d}"
    return _agent_id_cache[key]


def _get(obj, *names, default=""):
    """Thử lần lượt nhiều tên thuộc tính/khoá có thể có (hỗ trợ cả object
    lẫn dict — payload thô từ telemetry_bridge là dict), trả về giá trị
    đầu tiên tìm thấy."""
    if obj is None:
        return default
    for name in names:
        val = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
        if val is not None:
            return val
    return default


def _extract_tokens(obj) -> int:
    """Dò số tokens ở NHIỀU TẦNG lồng nhau khác nhau tuỳ version CrewAI /
    provider LLM: có thể nằm trực tiếp ở obj.usage / obj.token_usage,
    hoặc lồng sâu hơn trong obj.response.usage, obj.reply.usage,
    obj.raw.usage... Không tìm được thì trả về 0 (không đoán bừa)."""
    if obj is None:
        return 0

    candidates = [_get(obj, "usage", "token_usage", "usage_metrics", default=None)]
    for sub_name in ("response", "reply", "raw", "output", "result"):
        sub = _get(obj, sub_name, default=None)
        if sub is not None:
            candidates.append(_get(sub, "usage", "token_usage", default=None))

    for usage in candidates:
        if usage is None:
            continue

        total = _get(usage, "total_tokens", "totalTokens", "total", default=None)
        if total:
            try:
                return int(total)
            except (TypeError, ValueError):
                pass

        prompt     = _get(usage, "prompt_tokens", "promptTokens", default=0) or 0
        completion = _get(usage, "completion_tokens", "completionTokens", default=0) or 0
        try:
            total_pc = int(prompt) + int(completion)
        except (TypeError, ValueError):
            total_pc = 0
        if total_pc:
            return total_pc

    return 0


class _SimpleStatus:
    """Giả lập AgentEvent (core/monitoring/models.py) để tương thích
    với agent_monitor._on_agent_status() vốn đọc .agent_id/.status/.task"""
    def __init__(self, agent_id, status, task):
        self.agent_id = agent_id
        self.status = status
        self.task = task


class CrewAIEventBridge:
    """
    Tự động dò TOÀN BỘ class Event có trong module 'types' của CrewAI
    (không cần biết trước tên class — dùng inspect, giống ý tưởng gốc),
    đăng ký handler cho từng class, rồi dịch sang string event nội bộ.
    """

    def __init__(self):
        self._active = False

    def is_available(self) -> bool:
        return _crewai_bus is not None

    def activate(self):
        """Gọi 1 LẦN DUY NHẤT, ĐỒNG BỘ, ngay khi Orchestrator khởi tạo —
        để đảm bảo không có event nào của CrewAI bị bắn ra mà không ai bắt."""
        if self._active:
            return

        if not self.is_available():
            msg = (f"[CrewAIEventBridge] Không tìm thấy event bus thật của CrewAI "
                   f"(đã thử: {[p[0] for p in _CANDIDATE_PATHS]}). "
                   f"Kiểm tra lại version crewai đang cài.")
            logger.warning(msg)
            print(msg)  # in thẳng ra console, không phụ thuộc cấu hình logging
            return

        event_classes = [
            obj for _, obj in inspect.getmembers(_crewai_event_types)
            if inspect.isclass(obj)
            and issubclass(obj, _crewai_base_event)
            and obj is not _crewai_base_event
        ]

        for cls in event_classes:
            self._register(cls)

        self._active = True
        msg = f"[CrewAIEventBridge] Đã kết nối {len(event_classes)} loại event thật của CrewAI: {[c.__name__ for c in event_classes]}"
        print(msg)
        event_bus.publish("SYSTEM_LOG", message=msg)

    # --------------------------------------------------------
    def _register(self, event_cls):
        def _handler(*args, **kwargs):
            # QUAN TRỌNG: CrewAIEventsBus gọi handler với SỐ LƯỢNG THAM SỐ VỊ
            # TRÍ KHÁC NHAU tuỳ nơi phát ra event (đã thấy log lỗi thực tế:
            # "takes from 0 to 2 positional arguments but 3 were given").
            # Handler cũ chỉ nhận tối đa 2 positional -> crash 100% mọi lần
            # gọi -> _translate() không bao giờ chạy -> Console gần như trống.
            # Sửa: nhận *args bất kỳ, tự dò đâu là "event" (instance của
            # đúng event_cls hoặc BaseEvent) trong số các tham số nhận được.
            event  = kwargs.get("event")
            source = kwargs.get("source")

            if event is None:
                for a in args:
                    if isinstance(a, event_cls) or (
                        _crewai_base_event is not None and isinstance(a, _crewai_base_event)
                    ):
                        event = a
                        break
                if event is None and args:
                    event = args[-1]   # fallback: tham số cuối cùng thường là event

            if source is None:
                for a in args:
                    if a is not event:
                        source = a
                        break

            try:
                self._translate(event_cls, source, event)
            except Exception as ex:
                logger.exception("[CrewAIEventBridge] Lỗi khi dịch event %s: %s", event_cls.__name__, ex)

        registered = False
        for attempt in (
            lambda: _crewai_bus.on(event_cls)(_handler),
            lambda: _crewai_bus.register_handler(event_cls, _handler),
            lambda: _crewai_bus.subscribe(event_cls, _handler),
        ):
            try:
                attempt()
                registered = True
                break
            except Exception:
                continue

        if not registered:
            msg = f"[CrewAIEventBridge] Không đăng ký được listener cho {event_cls.__name__}"
            logger.warning(msg)
            print(msg)

    # --------------------------------------------------------
    def _translate(self, event_cls, source, event):
        """
        Dịch 1 event thật của CrewAI sang event nội bộ. Làm 2 việc song song:
          1) VÉT SẠCH: bắn nguyên payload thô (mọi thuộc tính của event, không
             bỏ sót gì) lên event_bus dưới đúng tên class gốc (VD: AGENTEXECUTIONSTARTEDEVENT).
             Dùng để debug / xem đầy đủ dữ liệu thật qua recorder.by_name(...).
          2) DỊCH TƯƠNG THÍCH NGƯỢC: map sang các string event cũ
             (AGENT_CREATED, LLM_CALL, ...) mà agent_monitor.py / telemetry_bridge.py
             / table_view.py đang hiểu sẵn, để Dashboard chạy được ngay không cần sửa.
        Best-effort: tên thuộc tính có thể khác nhau giữa các version CrewAI nên
        dò nhiều tên khả dĩ; không map được vẫn không mất dữ liệu vì bước (1)
        đã lưu nguyên payload thô rồi.
        """

        # --- (1) VÉT SẠCH: bắn nguyên payload thô kèm tên class gốc ---
        event_type_str = event_cls.__name__.upper()

        if hasattr(event, "__dict__"):
            raw_payload = dict(vars(event))
        elif isinstance(event, dict):
            raw_payload = dict(event)
        else:
            raw_payload = {"raw_data": str(event)}

        raw_payload["_cls_name"] = event_cls.__name__
        raw_payload["_source_module"] = source.__class__.__name__ if source else "unknown"

        event_bus.publish(event_type_str, payload=raw_payload)
        event_bus.publish("SYSTEM_LOG", message=f"[VÉT SẠCH - {event_type_str}] Dữ liệu: {raw_payload}")

        # --- (2) DỊCH TƯƠNG THÍCH NGƯỢC cho agent_monitor/telemetry_bridge/table_view ---
        # Dùng ĐÚNG TÊN CLASS (không heuristic nữa) vì giờ đã biết chính xác
        # 95 tên class thật từ log khởi động. Heuristic cũ ("agent" in name and
        # "start" in name") từng bắt luôn cả AgentReasoningStartedEvent, khiến
        # mỗi bước suy luận của agent bị hiểu nhầm thành "tạo agent mới".
        cls_name = event_cls.__name__

        agent_obj = _get(event, "agent", default=None)
        if agent_obj is not None:
            agent_id = _stable_agent_id(agent_obj)
            agent_name = _get(agent_obj, "role", "name", default=f"Agent-{agent_id}")
            role = _get(agent_obj, "role", default="Worker")
        else:
            agent_id = _get(event, "agent_id", default="?")
            agent_name = _get(event, "agent_role", default="Agent")
            role = _get(event, "role", default="Worker")

        # ---- Agent lifecycle (thực thi task) ----
        if cls_name == "AgentExecutionStartedEvent":
            event_bus.publish("AGENT_CREATED", agent_id=agent_id, name=agent_name, role=role)
            event_bus.publish(
                "AGENT_STATUS",
                event=_SimpleStatus(agent_id, "running",
                    str(_get(event, "task", "task_description", default=""))[:120]),
            )

        elif cls_name == "AgentExecutionCompletedEvent":
            event_bus.publish("AGENT_FINISHED", agent_id=agent_id)

        elif cls_name == "AgentExecutionErrorEvent":
            event_bus.publish(
                "AGENT_STATUS",
                event=_SimpleStatus(agent_id, "error", str(_get(event, "error", default=""))),
            )

        # ---- Agent reasoning (suy luận trước khi hành động) — KHÔNG tạo
        # agent mới, chỉ đổi trạng thái hiển thị "đang suy nghĩ" ----
        elif cls_name == "AgentReasoningStartedEvent":
            event_bus.publish(
                "AGENT_STATUS", event=_SimpleStatus(agent_id, "thinking", "Đang suy luận..."))

        elif cls_name in ("AgentReasoningCompletedEvent", "AgentReasoningFailedEvent"):
            event_bus.publish(
                "AGENT_STATUS", event=_SimpleStatus(agent_id, "running", ""))

        # ---- LLM ----
        elif cls_name == "LLMCallStartedEvent":
            event_bus.publish("LLM_CREATED", provider=_get(event, "provider", default="?"),
                               model=_get(event, "model", default="?"))

        elif cls_name == "LLMCallCompletedEvent":
            tokens = _extract_tokens(event)
            event_bus.publish("LLM_CALL", agent_id=agent_id,
                               model=_get(event, "model", default=""), tokens=tokens)

        elif cls_name == "LLMCallFailedEvent":
            err = _get(event, "error", default="")
            # Trước đây publish("SYSTEM_LOG", ...) — không ai subscribe tên
            # này để hiển thị lên table_view (chỉ EventRecorder ghi lại im
            # lặng), nên lỗi LLM sẽ KHÔNG BAO GIỜ hiện trên Console dù bạn
            # đang nhìn Dashboard. Đổi sang AGENT_STATUS (đã có handler
            # push_event trong telemetry_bridge) để lỗi hiện ngay lập tức.
            event_bus.publish(
                "AGENT_STATUS",
                event=_SimpleStatus(agent_id, "error", f"LLM lỗi: {err}"),
            )

        # ---- Tool usage ----
        elif cls_name == "ToolUsageStartedEvent":
            event_bus.publish("TOOL_START", agent_id=agent_id,
                               tool_name=_get(event, "tool_name", default="tool"))

        elif cls_name == "ToolUsageFinishedEvent":
            event_bus.publish("TOOL_DONE", agent_id=agent_id,
                               tool_name=_get(event, "tool_name", default="tool"))

        elif cls_name == "ToolUsageErrorEvent":
            err = _get(event, "error", default="")
            tool = _get(event, "tool_name", default="tool")
            event_bus.publish("TOOL_DONE", agent_id=agent_id,
                               tool_name=f"❌ {tool} (lỗi: {str(err)[:80]})")

        # ---- Task ----
        elif cls_name == "TaskStartedEvent":
            event_bus.publish(
                "AGENT_STATUS",
                event=_SimpleStatus(agent_id, "running", str(_get(event, "task", "description", default=""))[:120]),
            )

        elif cls_name == "TaskCompletedEvent":
            event_bus.publish("TASK_DONE", role=role, result=str(_get(event, "output", "raw", default="")))

        elif cls_name == "TaskFailedEvent":
            err = _get(event, "error", default="")
            event_bus.publish("TASK_DONE", role=role, result=f"❌ LỖI: {str(err)[:150]}")

        # ---- Crew ----
        elif cls_name == "CrewKickoffStartedEvent":
            agents = _get(source, "agents", default=[]) or []
            event_bus.publish("CREW_START", agent_count=len(agents))
            event_bus.publish("ENGINE_START", goal=str(_get(event, "inputs", default="")))

        elif cls_name == "CrewKickoffCompletedEvent":
            event_bus.publish("CREW_DONE", result=str(_get(event, "output", default="")))
            event_bus.publish("ENGINE_STOPPED")

        elif cls_name == "CrewKickoffFailedEvent":
            err = _get(event, "error", default="")
            event_bus.publish("CREW_DONE", result=f"❌ LỖI: {str(err)[:150]}")
            event_bus.publish("ENGINE_STOPPED", error=str(err))

        # Event không khớp tên nào ở trên (VD: các event Flow/Memory/Knowledge/
        # MCP/A2A/Checkpoint) vẫn không mất dữ liệu — đã được lưu đầy đủ ở
        # bước (1) VÉT SẠCH phía trên (event_type_str + SYSTEM_LOG), và được
        # telemetry_bridge._on_raw_crewai_event() hiển thị dạng thô lên Console.


# Singleton — import và gọi crewai_bridge.activate() trong orchestrator.py
crewai_bridge = CrewAIEventBridge()