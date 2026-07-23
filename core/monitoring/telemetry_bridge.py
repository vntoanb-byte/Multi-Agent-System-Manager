# core/monitoring/telemetry_bridge.py
# ============================================================
#  TELEMETRY BRIDGE v2 — Khớp đúng API table_view.py mới
#
#  API table_view.py hiện tại:
#    upsert_agent / update_agent_status / increment_agent_done
#    push_event / log
#    set_workflow / update_workflow_node / animate_workflow_edge
#    set_metric / push_task_sample
#    set_agent_load / add_tokens / add_llm_call   ← ĐÂY là chỗ bị miss
#    set_status / set_session_label
#
#  Events được subscribe (kênh "tương thích" — do crewai_bridge.py dịch sẵn):
#    AGENT_CREATED / AGENT_STATUS / AGENT_FINISHED
#    TASK_DONE / MESSAGE
#    ENGINE_START / ENGINE_STOPPED
#    CREW_START / CREW_DONE
#    LLM_CREATED / LLM_CALL
#    TOOL_START / TOOL_DONE
#    FILE_CREATE / FILE_WRITE
#
#  + Kênh "thô" (v3, mới thêm): crewai_bridge.py còn bắn thêm 1 bản event
#    NGUYÊN GỐC, tên viết hoa liền không dấu gạch dưới, đúng tên class
#    thật của CrewAI — VD: AGENTEXECUTIONSTARTEDEVENT, LLMREPLYEVENT...
#    kèm payload={...toàn bộ thuộc tính thô...}. Một số loại (như
#    LLMREPLYEVENT) không khớp pattern dịch ở kênh tương thích nên trước
#    đây bị rơi mất, chỉ nằm im trong SYSTEM_LOG. Handler
#    _on_raw_crewai_event() bên dưới bắt TOÀN BỘ kênh thô này bằng
#    wildcard, chỉ xử lý những tên không có "_" (để không đụng vào các
#    event tương thích ở trên, tránh hiện trùng 2 lần).
# ============================================================

from datetime import datetime
from core.monitoring.event_bus_1 import event_bus
# Dùng CHUNG với crewai_bridge.py để 2 kênh (thô + tương thích) luôn ra
# cùng 1 agent_id cho cùng 1 agent, và cùng 1 cách dò token sâu nhiều tầng.
from core.monitoring.crewai_bridge import _stable_agent_id, _get, _extract_tokens


class TelemetryBridge:

    def __init__(self, table_view=None, list_view=None):
        self._table_view  = table_view
        self._list_view   = list_view
        self._task_count  = 0
        self._token_total = 0
        self._call_count  = 0
        # FIX: lưu nodes/edges để tự build workflow khi agent được tạo
        self._workflow_nodes: list = []
        self._workflow_edges: list = []
        self._subscribe()

    def set_table_view(self, table_view):
        self._table_view = table_view

    def set_list_view(self, list_view):
        self._list_view = list_view

    # ── Subscribe tất cả event ───────────────────────────────
    def _subscribe(self):
        event_bus.subscribe("AGENT_CREATED",  self._on_agent_created)
        event_bus.subscribe("AGENT_STATUS",   self._on_agent_status)
        event_bus.subscribe("AGENT_FINISHED", self._on_agent_finished)
        event_bus.subscribe("TASK_DONE",      self._on_task_done)
        event_bus.subscribe("MESSAGE",        self._on_message)
        event_bus.subscribe("ENGINE_START",   self._on_engine_start)
        event_bus.subscribe("ENGINE_STOPPED", self._on_engine_stopped)
        event_bus.subscribe("CREW_START",     self._on_crew_start)
        event_bus.subscribe("CREW_DONE",      self._on_crew_done)
        # ✅ LLM events — đây là nguyên nhân không hiện LLM call
        event_bus.subscribe("LLM_CREATED",    self._on_llm_created)
        event_bus.subscribe("LLM_CALL",       self._on_llm_call)
        # Tool events
        event_bus.subscribe("TOOL_START",     self._on_tool_start)
        event_bus.subscribe("TOOL_DONE",      self._on_tool_done)
        # File events — cho ListView
        event_bus.subscribe("FILE_CREATE",    self._on_file_create)
        event_bus.subscribe("FILE_WRITE",     self._on_file_write)

        # ✅ v3 — Kênh THÔ: bắt toàn bộ event mà crewai_bridge.py bắn ra
        # nguyên tên class CrewAI (AGENTEXECUTIONSTARTEDEVENT, LLMREPLYEVENT...)
        event_bus.subscribe_all(self._on_raw_crewai_event)

    # ── Helpers ──────────────────────────────────────────────
    def _tv(self):
        return self._table_view

    def _lv(self):
        return self._list_view

    def _now(self):
        return datetime.now().strftime("%H:%M:%S")

    # ════════════════════════════════════════════════════════
    #  AGENT EVENTS
    # ════════════════════════════════════════════════════════

    def _on_agent_created(self, event):
        tv = self._tv()
        if not tv:
            return
        agent_id = event.get("agent_id", "?")
        name     = event.get("name", "Agent")
        role     = event.get("role", "Worker")
        tv.upsert_agent(agent_id, name, role,
                        status="waiting", start_time=datetime.now())
        tv.push_event("AGENT_START", agent_id=agent_id,
                      message=f"Agent {name} ({role}) đã sẵn sàng")

        # ── FIX 2A: Tự động thêm node vào WorkflowPanel ─────
        # Không cần đợi set_workflow() từ Orchestrator
        self._workflow_nodes.append({
            "id":     agent_id,
            "label":  name,
            "role":   role,
            "status": "waiting",
        })
        if len(self._workflow_nodes) > 1:
            prev = self._workflow_nodes[-2]
            self._workflow_edges.append((prev["id"], agent_id))
        # Vẽ lại workflow mỗi khi có agent mới
        tv.after(0, lambda: tv.set_workflow(
            list(self._workflow_nodes),
            list(self._workflow_edges)
        ))

    def _on_agent_status(self, event):
        tv = self._tv()
        if not tv:
            return
        info = event.get("event")
        if not info:
            return
        agent_id = getattr(info, "agent_id", "?")
        status   = getattr(info, "status",   "running")
        task     = getattr(info, "task",     "")
        tv.update_agent_status(agent_id, status, task)
        tv.push_event("AGENT_STATUS", agent_id=agent_id,
                      message=task or f"Trạng thái: {status}")

        # ── FIX 2B: Đồng bộ WorkflowPanel theo trạng thái ──
        workflow_status = "waiting"
        s = status.lower()
        if any(k in s for k in ["thực thi","chạy","running","think"]):
            workflow_status = "running"
        elif any(k in s for k in ["hoàn thành","done","xong","✅","🏁"]):
            workflow_status = "done"
        elif any(k in s for k in ["lỗi","error","❌"]):
            workflow_status = "error"
        elif any(k in s for k in ["dừng","stop","🛑"]):
            workflow_status = "error"
        tv.after(0, lambda: tv.update_workflow_node(agent_id, workflow_status))

        # ── FIX 3: set_agent_load theo trạng thái ───────────
        load = 0.0
        if workflow_status == "running": load = 0.85
        elif workflow_status == "done":  load = 0.0
        elif workflow_status == "error": load = 0.0
        else:                            load = 0.05
        tv.after(0, lambda: tv.set_agent_load(agent_id, load, agent_id))

    def _on_agent_finished(self, event):
        tv = self._tv()
        if not tv:
            return
        agent_id = event.get("agent_id", "?")
        tv.update_agent_status(agent_id, "done", "🏁 Hoàn thành")
        tv.increment_agent_done(agent_id)
        tv.push_event("AGENT_DONE", agent_id=agent_id,
                      message="Agent hoàn thành công việc")
        # Đồng bộ workflow + reset load
        tv.after(0, lambda: tv.update_workflow_node(agent_id, "done"))
        tv.after(0, lambda: tv.set_agent_load(agent_id, 0.0, agent_id))

    # ════════════════════════════════════════════════════════
    #  LLM EVENTS
    # ════════════════════════════════════════════════════════

    def _on_llm_created(self, event):
        """LLM được khởi tạo — log lên Console, cập nhật metric."""
        tv = self._tv()
        if not tv:
            return
        provider = event.get("provider", "?")
        model    = event.get("model", "?")
        tv.push_event("SYSTEM", message=f"🤖 LLM sẵn sàng: [{provider}] {model}")
        tv.set_status(f"LLM: {model}", active=True)

    def _on_llm_call(self, event):
        """
        Mỗi lần LLM được gọi thật sự.
        → Hiện số LLM Calls trong Runtime Monitor.
        """
        tv = self._tv()
        if not tv:
            return
        agent_id = event.get("agent_id", "")
        tokens   = event.get("tokens", 0)
        model    = event.get("model", "")

        self._call_count += 1
        self._token_total += tokens

        tv.add_llm_call()
        if tokens:
            tv.add_tokens(tokens)

        tv.set_metric("llm_calls", "LLM Calls", self._call_count,
                      icon="🔁", color="#e67e22")
        tv.set_metric("tokens", "Tokens", self._token_total,
                      icon="🧠", color="#9b59b6")

        msg = f"Gọi LLM"
        if model:
            msg += f" [{model}]"
        if tokens:
            msg += f" — {tokens} tokens"
        tv.push_event("LLM_CALL", agent_id=agent_id, message=msg)

    # ════════════════════════════════════════════════════════
    #  TOOL EVENTS
    # ════════════════════════════════════════════════════════

    def _on_tool_start(self, event):
        tv = self._tv()
        if not tv:
            return
        agent_id  = event.get("agent_id", "")
        tool_name = event.get("tool_name", "tool")
        tv.push_event("TOOL_START", agent_id=agent_id,
                      message=f"Gọi công cụ: {tool_name}")
        tv.update_agent_status(agent_id, "running", f"Dùng {tool_name}...")

    def _on_tool_done(self, event):
        tv = self._tv()
        if not tv:
            return
        agent_id  = event.get("agent_id", "")
        tool_name = event.get("tool_name", "tool")
        tv.push_event("TOOL_DONE", agent_id=agent_id,
                      message=f"Xong: {tool_name}")

    # ════════════════════════════════════════════════════════
    #  TASK / CREW / ENGINE EVENTS
    # ════════════════════════════════════════════════════════

    def _on_task_done(self, event):
        tv = self._tv()
        if not tv:
            return
        self._task_count += 1
        role   = event.get("role", "Agent")
        result = event.get("result", "")[:100]

        tv.push_event("TOOL_DONE", agent_id=role,
                      message=f"Task hoàn thành: {result}")
        tv.set_metric("tasks_done", "Tasks Done", self._task_count,
                      icon="✅", color="#27ae60")
        tv.push_task_sample(self._task_count)

    def _on_message(self, event):
        tv = self._tv()
        if not tv:
            return
        from_agent = event.get("from_agent", "?")
        to_agent   = event.get("to_agent", "ALL")
        message    = event.get("message", "")
        tv.push_event("MESSAGE", agent_id=from_agent,
                      message=f"→ {to_agent}: {message}")
        try:
            tv.animate_workflow_edge(from_agent, to_agent)
        except Exception:
            pass

    def _on_engine_start(self, event):
        tv = self._tv()
        if not tv:
            return
        goal = event.get("goal", "")[:80]
        tv.set_status("Engine đang chạy…", active=True)
        tv.set_session_label(
            f"Session: {datetime.now().strftime('%H%M%S')}")
        tv.push_event("SYSTEM",
                      message=f"🖥️ Bắt đầu: {goal}")

    def _on_engine_stopped(self, event):
        tv = self._tv()
        if not tv:
            return
        err = event.get("error")
        if err:
            tv.set_status("Đã dừng (lỗi).", active=False)
            tv.push_event("SYSTEM", message=f"🛑 Engine dừng vì lỗi: {err}")
        else:
            tv.set_status("Đã dừng.", active=False)
            tv.push_event("SYSTEM", message="🛑 Engine dừng")

    def _on_crew_start(self, event):
        tv = self._tv()
        if not tv:
            return
        count = event.get("agent_count", 0)
        tv.set_metric("agents", "Active Agents", count,
                      icon="👥", color="#1abc9c")
        tv.push_event("SYSTEM",
                      message=f"👥 Crew khởi động: {count} agents")

    def _on_crew_done(self, event):
        tv = self._tv()
        if not tv:
            return
        result = event.get("result", "")[:100]
        tv.set_status("Crew hoàn thành.", active=False)
        tv.push_event("AGENT_DONE",
                      message=f"🏁 Crew xong! {result}")

    # ════════════════════════════════════════════════════════
    #  FILE EVENTS → ListView
    # ════════════════════════════════════════════════════════

    def _on_file_create(self, event):
        lv = self._lv()
        if not lv:
            return
        lv.record_file_create(
            filepath = event.get("filepath", ""),
            content  = event.get("content", ""),
            agent_id = event.get("agent_id", ""),
        )

    def _on_file_write(self, event):
        lv = self._lv()
        if not lv:
            return
        lv.record_file_write(
            filepath    = event.get("filepath", ""),
            old_content = event.get("old_content", ""),
            new_content = event.get("new_content", ""),
            agent_id    = event.get("agent_id", ""),
        )

    # ════════════════════════════════════════════════════════
    #  v3 — KÊNH THÔ: mọi event nguyên tên class CrewAI
    #  (AGENTEXECUTIONSTARTEDEVENT, LLMREPLYEVENT, TOOLUSAGESTARTEDEVENT...)
    #  do crewai_bridge.py bắn ra kèm payload={...toàn bộ thuộc tính thô...}
    # ════════════════════════════════════════════════════════

    def _on_raw_crewai_event(self, event):
        name = event.get("event", "")

        # Bỏ qua: (a) không phải string tên event, (b) là các event tương
        # thích cũ đã có handler riêng ở trên (luôn có dấu "_", VD:
        # AGENT_CREATED, LLM_CALL...), tránh xử lý/hiện trùng 2 lần.
        if not isinstance(name, str) or "_" in name or not name:
            return

        tv = self._tv()
        if not tv:
            return

        payload = event.get("payload") or {}

        # ---- agent_id: DÙNG CHUNG _stable_agent_id với kênh tương thích ----
        # Trước đây kênh thô tự lấy payload.get("agent_id") (thường rỗng vì
        # CrewAI không có field này, chỉ có object "agent") -> lệch pha với
        # kênh tương thích (dùng id(agent_obj) băm qua _stable_agent_id).
        # Kết quả là dữ liệu bị tách thành 2 "agent ảo" khác nhau trên UI.
        agent_obj = payload.get("agent")
        if agent_obj is not None:
            agent_id = _stable_agent_id(agent_obj)
        else:
            agent_id = str(payload.get("agent_id") or "")
        role = _get(agent_obj, "role", default="") or _get(payload, "role", "agent_role", default="")

        # ---- LLM trả lời (LLMREPLYEVENT, LLMRESPONSEEVENT, LLM*COMPLETED...) ----
        if "LLM" in name and ("REPLY" in name or "RESPONSE" in name or "COMPLET" in name):
            tokens = _extract_tokens(payload)       # dò sâu nhiều tầng, không chỉ payload["usage"] nông
            model  = _get(payload, "model", "model_name", default="")

            # Tái sử dụng _on_llm_call() thay vì tự cộng số ở đây — trước
            # đây kênh thô CHỈ push_event() để hiện chữ, quên mất add_llm_call()
            # / add_tokens() nên "LLM Calls" và "Tokens" trên Runtime Monitor
            # không bao giờ tăng dù Console vẫn thấy log chạy qua.
            self._on_llm_call({"agent_id": agent_id, "tokens": tokens, "model": model})

            reply = _get(payload, "response", "content", "text", "output", "reply", "raw", default="")
            if reply:
                msg = "💬 LLM trả lời"
                if role:
                    msg += f" ({role})"
                msg += f": {str(reply)[:200]}"
                tv.push_event("LLM_CALL", agent_id=agent_id, message=msg)

        elif "LLM" in name and "START" in name:
            model = _get(payload, "model", "model_name", default="")
            tv.push_event("SYSTEM", message=f"🧠 Gọi LLM{f' [{model}]' if model else ''}...")

        # ---- Agent bắt đầu / kết thúc thực thi ----
        elif "AGENT" in name and "START" in name:
            task = _get(payload, "task", "task_description", default="")
            msg = f"▶️ {role or 'Agent'} bắt đầu"
            if task:
                msg += f": {str(task)[:120]}"
            tv.push_event("AGENT_START", agent_id=agent_id, message=msg)

        elif "AGENT" in name and ("COMPLET" in name or "FINISH" in name):
            tv.push_event("AGENT_DONE", agent_id=agent_id,
                          message=f"🏁 {role or 'Agent'} hoàn thành")

        elif "AGENT" in name and "ERROR" in name:
            err = _get(payload, "error", "message", default="")
            tv.push_event("AGENT_ERROR", agent_id=agent_id,
                          message=f"❌ Lỗi: {str(err)[:150]}")

        # ---- Tool ----
        elif "TOOL" in name and "START" in name:
            tool = _get(payload, "tool_name", "tool", default="tool")
            tv.push_event("TOOL_START", agent_id=agent_id, message=f"🔧 Gọi công cụ: {tool}")

        elif "TOOL" in name and ("FINISH" in name or "COMPLET" in name or "ERROR" in name):
            tool = _get(payload, "tool_name", "tool", default="tool")
            tv.push_event("TOOL_DONE", agent_id=agent_id, message=f"🔩 Xong: {tool}")

        # ---- Task / Crew ----
        elif "TASK" in name and ("COMPLET" in name or "DONE" in name):
            result = _get(payload, "output", "raw", default="")
            tv.push_event("TOOL_DONE", agent_id=role,
                          message=f"✅ Task xong: {str(result)[:100]}")

        elif "CREW" in name and "START" in name:
            tv.push_event("SYSTEM", message="👥 Crew khởi động (CrewAI thật)")

        elif "CREW" in name and ("COMPLET" in name or "DONE" in name):
            tv.push_event("AGENT_DONE", message="🏁 Crew hoàn thành (CrewAI thật)")

        # ---- Không khớp pattern nào -> vẫn hiện thô để không mất dữ liệu ----
        else:
            short = {k: v for k, v in list(payload.items())[:6]}
            tv.push_event("SYSTEM", message=f"[{name}] {short}")


# Singleton
telemetry_bridge = TelemetryBridge()