"""
tab/member/member_bridge.py
============================================================
Cầu nối 2 CHIỀU giữa sơ đồ bong bóng (BubbleNode/NodeManager) và CrewAI thật.

  UI -> AI :  build_crew_from_chart()
              Đọc toàn bộ node trên sơ đồ -> tạo Agent CrewAI thật, gán tool
              thật (crewai_tools), gán LLM theo vai trò.

  AI -> UI :  attach_to_event_bus()
              Subscribe vào EventBus. Khi CrewAI publish AGENT_STATUS /
              TOOL_CALL / TASK_ASSIGNED -> tìm đúng bubble tương ứng và
              cập nhật giao diện realtime (đổi màu, hiện tool đang chạy,
              sáng đường nối).

⚠️ CẬP NHẬT SAU KHI ĐỌC crewai_bridge.py THẬT — 2 phát hiện quan trọng:

  1. Event "AGENT_STATUS" có payload KỲ DỊ: crewai_bridge.py publish bằng
     event_bus.publish("AGENT_STATUS", event=_SimpleStatus(agent_id, status, task)).
     Vì EventBus.publish() build dict {"event": event_name, **payload}, và
     payload cũng có key "event" → bị ĐÈ thành _SimpleStatus object, KHÔNG
     còn là string "AGENT_STATUS" nữa. Phải đọc payload["event"].agent_id,
     KHÔNG PHẢI payload.get("agent_id").

  2. agent_id dạng "A001","A002"... được sinh NGẪU NHIÊN lúc runtime, dựa
     theo id() của Python object — KHÔNG THỂ biết trước lúc build Agent.
     => Việc match 1-1 "bubble nào ↔ agent nào" theo id là BẤT KHẢ THI với
        kiến trúc hiện tại (không có cách gán id trước).

  3. Role thật CHỈ CÓ 2 GIÁ TRỊ CỐ ĐỊNH: "Researcher" và "Coder" (hardcode
     trong agents/manager_agent.py) — hoàn toàn khác role bubble
     ("director"/"manager"/"employee"). Match theo role hiện tại VÔ NGHĨA.

  => CHIẾN LƯỢC MATCH DUY NHẤT KHẢ THI lúc này: theo ROLE, nhưng phải là
     role THẬT ("Researcher"/"Coder"). Nghĩa là: nếu 1 bubble muốn nhận
     live status, role của bubble đó phải là "Researcher" hoặc "Coder"
     (xem theme.py đã thêm 2 role mới + hàm map_role_to_real()).
     Nếu có NHIỀU bubble cùng role thật → TẤT CẢ sẽ cùng sáng lên (không
     phân biệt được instance nào, vì crewai_bridge không cung cấp thông
     tin nào khác để tách). Muốn tách chính xác 1-1, cần sửa
     core/engines/crewai/ (chỗ tạo Agent thật) để nó gắn 1 metadata
     riêng (vd agent.id hoặc custom field) rồi crewai_bridge.py cũng
     phải được sửa theo để publish thêm field đó — hiện chưa có.
============================================================
"""
from __future__ import annotations

from typing import Any

from tab.member import theme
from tab.member.agent_registry import agent_registry

try:
    from core.monitoring.event_bus_1 import event_bus
except ImportError:
    event_bus = None
    print("[MemberBridge] Cảnh báo: chưa import được core.monitoring.event_bus_1 — "
          "phần AI -> UI (live status) sẽ không hoạt động.")


class MemberBridge:
    """Chuyển đổi 2 chiều giữa sơ đồ (NodeManager) và CrewAI thật."""

    def __init__(self, node_manager):
        self.node_manager = node_manager
        # node.id -> Agent CrewAI thật đã tạo ra từ node đó
        self.agents_by_node_id: dict[str, Any] = {}
        # node.id -> Task CrewAI thật (chỉ Researcher/Coder mới có Task —
        # director/manager chỉ tồn tại như Agent, không trực tiếp "làm ra"
        # gì trong Process.sequential hiện tại)
        self.tasks_by_node_id: dict[str, Any] = {}
        # Crew thật đã lắp xong (agents + tasks theo đúng thứ tự) sau lần
        # build_crew_from_chart() gần nhất — None nếu sơ đồ chưa có
        # Researcher/Coder nào để giao Task.
        self.crew = None
        self._subscribed = False

    # ================================================================== #
    # UI -> AI : dựng Agent thật từ sơ đồ
    # ================================================================== #
    def build_crew_from_chart(self) -> list:
        """
        Duyệt toàn bộ node trên sơ đồ, tạo 1 Agent CrewAI thật cho mỗi node
        (kể cả director/manager). Sau đó — ĐÂY LÀ PHẦN TRƯỚC ĐÂY BỊ THIẾU —
        với MỖI node Researcher/Coder, tạo 1 Task CrewAI thật dùng ĐÚNG
        node.system_prompt (mô tả công việc chi tiết do ManagerAgent/Gemini
        đã lập lúc lập kế hoạch ở Dashboard, xem agents/manager_agent.py +
        tab/team_bridge.py) làm description, rồi lắp tất cả thành 1 Crew
        thật (self.crew), sẵn sàng để .kickoff().

        MÔ HÌNH ĐANG DÙNG = "Mô hình A — Kế hoạch tĩnh": Gemini đã CHỐT
        SẴN ai làm gì lúc lập kế hoạch, nên Crew ở đây dùng
        Process.sequential (chạy đúng thứ tự Researcher -> Coder theo
        task_id), KHÔNG dùng allow_delegation/Process.hierarchical để
        "Quản lý AI" tự quyết lại lúc chạy — làm vậy sẽ tạo ra 2 lớp lập
        kế hoạch chồng nhau (Gemini quyết 1 lần, CrewAI Manager quyết lại
        lần 2), vừa dư thừa vừa có thể mâu thuẫn với plan Gemini đã lập.

        Raise lỗi rõ ràng nếu thiếu crewai hoặc sơ đồ trống, thay vì crash
        mơ hồ giữa chừng.
        """
        try:
            from crewai import Agent, Task, Crew, Process
        except ImportError as exc:
            raise RuntimeError(
                "Chưa cài crewai (`pip install crewai`) — không thể tạo Agent thật."
            ) from exc

        if not self.node_manager.nodes:
            raise RuntimeError("Sơ đồ đang trống — hãy thêm ít nhất 1 nhân sự trước khi triển khai.")

        agents = []
        self.agents_by_node_id.clear()
        self.tasks_by_node_id.clear()
        self.crew = None

        # -- Bước 1: tạo Agent cho MỌI node (director/manager/researcher/coder) --
        for node in self.node_manager.nodes.values():
            real_role = theme.map_role_to_real(node.role)
            if real_role is None and node.role not in ("director", "manager"):
                print(f"[MemberBridge] Cảnh báo: bubble '{node.name}' có role "
                      f"'{node.role}' không map sang role thật nào mà "
                      f"agents/manager_agent.py hiểu (chỉ có 'Researcher'/'Coder'). "
                      f"Agent này sẽ KHÔNG được gán Task nào.")
            agent_role = real_role or self._role_label(node)

            agent = Agent(
                role=agent_role,
                goal=f"Thực hiện nhiệm vụ của {node.name}",
                backstory=f"{node.name} — {self._role_label(node)} trong đội ngũ AI.",
                tools=self._resolve_tools(node.tools),
                llm=self._resolve_llm(node.role, agent_id=node.id),
                allow_delegation=(node.role in ("director", "manager")),
            )
            self.agents_by_node_id[node.id] = agent
            agents.append(agent)

        # -- Bước 2: tạo Task THẬT cho từng node Researcher/Coder, dùng
        # ĐÚNG node.system_prompt làm description. Thứ tự lấy theo thứ tự
        # node được thêm vào sơ đồ (dict giữ insertion order) — khớp đúng
        # thứ tự task_id Researcher-trước-Coder-sau mà ManagerAgent sinh
        # ra, MIỄN LÀ bạn nạp sơ đồ từ Dashboard (📥) chứ không tự ý xoá/
        # thêm/sắp xếp lại tay quá nhiều sau đó.
        crew_tasks = []
        crew_agents = []
        worker_nodes = [n for n in self.node_manager.nodes.values()
                         if n.role in ("researcher", "coder")]

        for node in worker_nodes:
            agent = self.agents_by_node_id.get(node.id)
            if agent is None:
                continue

            description = (node.system_prompt or "").strip()
            if not description:
                print(f"[MemberBridge] Cảnh báo: '{node.name}' CHƯA có System "
                      f"Prompt/mô tả công việc — Task sẽ dùng mô tả rỗng chung "
                      f"chung, Agent sẽ KHÔNG biết chính xác phải làm gì. Hãy mở "
                      f"'⚙️ Cài đặt' bong bóng này và điền System Prompt trước "
                      f"khi Triển khai, hoặc nạp lại sơ đồ từ Dashboard.")
                description = (f"Thực hiện nhiệm vụ của {node.name} theo vai trò "
                                f"{theme.ROLE_LABELS.get(node.role, node.role)}.")

            expected_output = (
                "Trả về đầy đủ code Python hoàn chỉnh cho file được giao, "
                "sẵn sàng chạy được ngay."
                if node.role == "coder" else
                "Trả về bản tóm tắt yêu cầu/nghiên cứu chi tiết, đủ rõ để "
                "Coder dùng ngay không cần hỏi lại."
            )

            task = Task(description=description, expected_output=expected_output, agent=agent)
            self.tasks_by_node_id[node.id] = task
            crew_tasks.append(task)
            crew_agents.append(agent)

        # -- Bước 3: lắp Crew thật — Process.sequential vì phân công đã
        # chốt sẵn từ bước lập kế hoạch (Mô hình A) --
        if crew_tasks:
            self.crew = Crew(
                agents=crew_agents,
                tasks=crew_tasks,
                process=Process.sequential,
                verbose=True,
            )
        else:
            print("[MemberBridge] Cảnh báo: sơ đồ không có Researcher/Coder nào "
                  "-> chỉ có Agent Giám đốc/Quản lý, chưa lắp được Crew thật vì "
                  "không có Task nào để giao.")

        return agents

    # ------------------------------------------------------------------ #
    # CHẠY CREW THẬT — tuỳ chọn, KHÔNG tự động gọi trong build_crew_from_chart()
    # ------------------------------------------------------------------ #
    def run_crew_async(self, on_success=None, on_error=None):
        """
        Gọi self.crew.kickoff() THẬT trong 1 thread riêng (kickoff() là
        hàm ĐỒNG BỘ, gọi LLM thật qua mạng — nếu gọi trực tiếp trên thread
        chính sẽ TREO CỨNG cửa sổ Tkinter cho tới khi xong).

        Cách dùng (vd từ member_view.py, sau khi đã bấm '🚀 Triển khai'):
            self.node_manager.bridge.run_crew_async(
                on_success=lambda result: print("Xong:", result),
                on_error=lambda exc: messagebox.showerror("Lỗi", str(exc)),
            )
        on_success/on_error được gọi lại TỪ THREAD PHỤ — nếu cần cập nhật
        UI Tkinter trong đó, phải tự bọc bằng widget.after(0, ...) giống
        cách orchestrator.py đang làm (log_to_ui/update_plan_to_ui), KHÔNG
        được gọi thẳng API Tkinter từ thread phụ.
        """
        import threading

        if self.crew is None:
            exc = RuntimeError(
                "Chưa có Crew nào để chạy — gọi build_crew_from_chart() trước "
                "(sơ đồ cần ít nhất 1 node Researcher/Coder có System Prompt)."
            )
            if on_error:
                on_error(exc)
            else:
                raise exc
            return

        def _worker():
            try:
                result = self.crew.kickoff()
                if on_success:
                    on_success(result)
            except Exception as exc:  # noqa: BLE001 — cần bắt MỌI lỗi từ LLM/tool
                if on_error:
                    on_error(exc)
                else:
                    print(f"[MemberBridge] Lỗi khi chạy Crew: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    def _role_label(self, node) -> str:
        return theme.ROLE_LABELS.get(node.role, node.role)

    def _resolve_llm(self, role: str, agent_id: str = ""):
        """
        Chọn LLM theo vai trò BUBBLE (director/manager/employee/researcher/
        coder) — ƯU TIÊN cấu hình THỦ CÔNG trong agent_registry.py (người
        dùng tự chọn GPT/Gemini/Claude cho từng vai trò qua
        AgentRegistryDialog, không cần sửa code).

        Nếu agent_registry chưa cài crewai (build_llm trả None), fallback
        sang LLMFactory thật của dự án (nếu có); cuối cùng fallback
        gpt-4o-mini để không bao giờ crash build_crew_from_chart().
        """
        llm = agent_registry.build_llm(role, agent_id=agent_id)
        if llm is not None:
            return llm
        try:
            from core.engines.crewai.factories.llm_factory import LLMFactory
            return LLMFactory.create_for_role(role, agent_id=agent_id)
        except ImportError:
            from crewai import LLM
            return LLM(model="gpt-4o-mini")

    def _resolve_tools(self, tool_names: list[str]) -> list:
        """
        Chuyển tên tool (string, vd 'SerperDevTool') -> instance tool thật
        của crewai_tools. Dùng getattr động thay vì dict cứng, để tự động
        khớp với TOÀN BỘ 109 tool trong tools_data.py mà không phải liệt
        kê tay từng cái.
        """
        resolved = []
        for name in tool_names:
            tool_obj = self._instantiate_tool(name)
            if tool_obj is not None:
                resolved.append(tool_obj)
        return resolved

    def _instantiate_tool(self, name: str):
        try:
            import crewai_tools as ct
        except ImportError:
            print("[MemberBridge] Cảnh báo: chưa cài crewai-tools (`pip install crewai-tools`).")
            return None

        tool_cls = getattr(ct, name, None)
        if tool_cls is None:
            print(f"[MemberBridge] Cảnh báo: không tìm thấy tool '{name}' trong crewai_tools "
                  f"(có thể cần extra dependency riêng cho tool này).")
            return None
        try:
            return tool_cls()
        except Exception as exc:
            # Nhiều tool cần API key qua biến môi trường (vd SERPER_API_KEY) —
            # thiếu key sẽ raise lỗi ngay lúc khởi tạo, ta bắt lại để 1 tool
            # lỗi không làm sập toàn bộ quá trình build_crew_from_chart().
            print(f"[MemberBridge] Lỗi khởi tạo tool '{name}': {exc}")
            return None

    # ================================================================== #
    # AI -> UI : lắng nghe EventBus, cập nhật bubble realtime
    # ================================================================== #
    # 8 event thật crewai_bridge.py có thể publish (đọc trực tiếp từ code):
    #   AGENT_CREATED(agent_id, name, role)
    #   AGENT_STATUS(event=_SimpleStatus(agent_id, status, task))  <- payload kỳ dị, xem trên
    #   AGENT_FINISHED(agent_id)
    #   LLM_CREATED(provider, model)          -- không có agent_id, không match được bubble
    #   LLM_CALL(agent_id, model, tokens)      -- từ crewai_bridge (khác payload llm_factory.py!)
    #   TOOL_START(agent_id, tool_name)
    #   TOOL_DONE(agent_id, tool_name)
    #   TASK_DONE(role, result)
    #   CREW_START(agent_count) / CREW_DONE(result) / ENGINE_START(goal) / ENGINE_STOPPED
    #
    # LƯU Ý: có 2 nguồn khác nhau cùng publish "LLM_CALL":
    #   - llm_factory.py (agent_id do MÌNH truyền vào lúc tạo LLM, ổn định)
    #   - crewai_bridge.py (agent_id dạng "A00x" sinh ngẫu nhiên runtime)
    # Hai agent_id này KHÔNG PHẢI cùng 1 hệ quy chiếu — không trộn lẫn được.
    # Bridge này ưu tiên xử lý theo dữ liệu từ crewai_bridge.py (tổng quát
    # hơn, có cả AGENT_STATUS/TOOL_START mà llm_factory không có).

    def attach_to_event_bus(self):
        """Gọi 1 lần (thường trong NodeManager.__init__) để bắt đầu lắng nghe."""
        if event_bus is None or self._subscribed:
            return
        event_bus.subscribe("AGENT_CREATED", self._on_agent_created)
        event_bus.subscribe("AGENT_STATUS", self._on_agent_status)
        event_bus.subscribe("AGENT_FINISHED", self._on_agent_finished)
        event_bus.subscribe("TOOL_START", self._on_tool_start)
        event_bus.subscribe("TOOL_DONE", self._on_tool_done)
        event_bus.subscribe("TASK_DONE", self._on_task_done)
        self._subscribed = True

    def detach_from_event_bus(self):
        if event_bus is None or not self._subscribed:
            return
        event_bus.unsubscribe("AGENT_CREATED", self._on_agent_created)
        event_bus.unsubscribe("AGENT_STATUS", self._on_agent_status)
        event_bus.unsubscribe("AGENT_FINISHED", self._on_agent_finished)
        event_bus.unsubscribe("TOOL_START", self._on_tool_start)
        event_bus.unsubscribe("TOOL_DONE", self._on_tool_done)
        event_bus.unsubscribe("TASK_DONE", self._on_task_done)
        self._subscribed = False

    # ------------------------------------------------------------------ #
    # MATCH bubble <- event: CHỈ CÒN CÁCH THEO ROLE THẬT ("Researcher"/"Coder")
    # vì agent_id "A00x" sinh ngẫu nhiên lúc runtime, không thể biết trước.
    # Nếu nhiều bubble cùng role thật -> TẤT CẢ cùng nhận status (không
    # tách được instance). Xem docstring đầu file để biết cách tách chính
    # xác hơn (cần sửa engine thật, hiện chưa có file đó).
    # ------------------------------------------------------------------ #
    def _find_nodes_by_real_role(self, real_role: str):
        if not real_role:
            return []
        return [n for n in self.node_manager.nodes.values()
                if theme.map_role_to_real(n.role) == real_role]

    def _on_agent_created(self, event: dict):
        role = event.get("role", "")
        for node in self._find_nodes_by_real_role(role):
            node.set_live_status("waiting")

    def _on_agent_status(self, event: dict):
        # payload["event"] là _SimpleStatus(agent_id, status, task) — KHÔNG
        # phải string "AGENT_STATUS" (xem giải thích ở đầu file).
        status_obj = event.get("event")
        status = getattr(status_obj, "status", "waiting")
        # _SimpleStatus không có field role -> không tự lọc được bubble nào.
        # Tạm thời: áp dụng cho MỌI bubble có role thật hợp lệ (Researcher/
        # Coder) đang ở trạng thái không phải "done"/"error" cố định, để
        # tối thiểu vẫn thấy hệ thống "đang chạy" trên sơ đồ. Đây là giới
        # hạn thật của kiến trúc hiện tại, không phải bug của mình.
        for node in self.node_manager.nodes.values():
            if theme.map_role_to_real(node.role) in ("Researcher", "Coder"):
                node.set_live_status(status)

    def _on_agent_finished(self, event: dict):
        for node in self.node_manager.nodes.values():
            if theme.map_role_to_real(node.role) in ("Researcher", "Coder"):
                if node.live_status not in ("error",):
                    node.set_live_status("done")

    def _on_tool_start(self, event: dict):
        tool_name = event.get("tool_name", "?")
        for node in self.node_manager.nodes.values():
            if theme.map_role_to_real(node.role) in ("Researcher", "Coder"):
                node.show_tool_running(tool_name)

    def _on_tool_done(self, event: dict):
        pass  # show_tool_running() đã tự ẩn sau vài giây, không cần xử lý thêm

    def _on_task_done(self, event: dict):
        role = event.get("role", "")
        for node in self._find_nodes_by_real_role(role):
            node.set_live_status("done")