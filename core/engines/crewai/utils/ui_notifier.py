# core/engines/crewai/utils/ui_notifier.py
# ============================================================
#  UI NOTIFIER — Giao tiếp với Dashboard (thread-safe)
#  Tất cả lệnh update UI đều đi qua đây
# ============================================================

from core.monitoring.event_bus_1 import event_bus


class UINotifier:

    def __init__(self, orchestrator=None):
        self.orchestrator = orchestrator
        self._subscribe_events()

    def _subscribe_events(self):
        """Lắng nghe EventBus → tự động đẩy lên UI"""
        event_bus.subscribe("AGENT_CREATED",  self._on_agent_created_event)
        event_bus.subscribe("AGENT_STATUS",   self._on_agent_status_event)
        event_bus.subscribe("AGENT_FINISHED", self._on_agent_finished_event)
        event_bus.subscribe("TASK_DONE",      self._on_task_done_event)
        event_bus.subscribe("LLM_CREATED",    self._on_llm_created_event)
        event_bus.subscribe("MESSAGE",        self._on_message_event)

    # ----------------------------------------------------------
    # Handlers từ EventBus
    # ----------------------------------------------------------
    def _on_agent_created_event(self, event):
        self.on_agent_created(
            event.get("agent_id", "?"),
            event.get("name", "Agent"),
            event.get("role", "Unknown"),
        )

    def _on_agent_status_event(self, event):
        info = event.get("event")
        if info:
            self.on_agent_status(
                getattr(info, "agent_id", "?"),
                getattr(info, "status", ""),
                getattr(info, "task", ""),
            )

    def _on_agent_finished_event(self, event):
        self.on_agent_status(
            event.get("agent_id", "?"),
            "🟢 Hoàn thành",
            ""
        )

    def _on_task_done_event(self, event):
        self.log(
            f"✅ Task {event.get('task_id')} [{event.get('role')}] "
            f"hoàn thành: {event.get('result', '')[:80]}"
        )

    def _on_llm_created_event(self, event):
        self.log(
            f"🤖 LLM [{event.get('provider')}] "
            f"model: {event.get('model')} đã sẵn sàng"
        )

    def _on_message_event(self, event):
        self.log(
            f"💬 [{event.get('from_agent')}→{event.get('to_agent')}]: "
            f"{event.get('message', '')[:100]}"
        )

    # ----------------------------------------------------------
    # Public methods — gọi trực tiếp từ engine/runner
    # ----------------------------------------------------------
    def log(self, message: str):
        """Gửi log lên Dashboard (thread-safe)"""
        if self.orchestrator and hasattr(self.orchestrator, "log_to_ui"):
            self.orchestrator.log_to_ui(message)
        else:
            print(f"[UINotifier] {message}")

    def on_agent_created(self, agent_id: str, name: str, role: str):
        """Thêm agent mới vào bảng Dashboard"""
        ui = self._get_ui()
        if ui and hasattr(ui, "add_new_agent_to_table"):
            ui.after(0, lambda: ui.add_new_agent_to_table(
                agent_id, name, role, "🟢 Đang đợi lệnh..."
            ))

    def on_agent_status(self, agent_id: str, status: str, task: str = ""):
        """Cập nhật trạng thái agent"""
        ui = self._get_ui()
        if ui and hasattr(ui, "update_agent_status"):
            ui.after(0, lambda: ui.update_agent_status(agent_id, status))
        if task:
            self.log(f"⚙️ [{agent_id}] {status}: {task[:60]}")

    def on_plan_ready(self, task_list: list):
        """Hiển thị kế hoạch lên bảng trái"""
        ui = self._get_ui()
        if ui and hasattr(ui, "update_plan_table"):
            ui.after(0, lambda: ui.update_plan_table(task_list))

    def on_crew_done(self, result):
        """Thông báo crew hoàn thành"""
        self.log(f"🏁 Crew hoàn thành! Kết quả: {str(result)[:200]}")
        ui = self._get_ui()
        if ui and hasattr(ui, "_reset_run_btn"):
            ui.after(0, ui._reset_run_btn)

    def on_error(self, error: str):
        """Thông báo lỗi"""
        self.log(f"❌ Lỗi: {error}")

    def _get_ui(self):
        if self.orchestrator and hasattr(self.orchestrator, "ui_dashboard"):
            return self.orchestrator.ui_dashboard
        return None
