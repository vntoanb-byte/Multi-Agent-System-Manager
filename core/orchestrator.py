# core/orchestrator.py — V4 hỗ trợ workflow 3 giai đoạn
import queue
import threading
import random

from agents.manager_agent import ManagerAgent
from core.engines.crewai  import CrewAIEngine
from core.monitoring.telemetry_bridge import telemetry_bridge
from core.monitoring.crewai_bridge import crewai_bridge


class Orchestrator:

    def __init__(self, ui_dashboard, ui_monitor=None, ui_list=None):
        self.ui_dashboard = ui_dashboard
        self.ui_monitor   = ui_monitor
        self.ui_list      = ui_list
        self.task_queue   = queue.Queue()
        self.active_agents = {}

        # Kết nối TelemetryBridge
        if ui_monitor:
            telemetry_bridge.set_table_view(ui_monitor)
        if ui_list:
            telemetry_bridge.set_list_view(ui_list)

        # Kích hoạt cầu nối tới event bus THẬT của CrewAI — bắt buộc
        # phải chạy đồng bộ TRƯỚC khi engine được tạo, để không có
        # event nào của CrewAI bị bắn ra mà không ai thu thập.
        crewai_bridge.activate()
        if not crewai_bridge.is_available():
            self.log_to_ui("⚠️ Không tìm thấy event bus thật của CrewAI — "
                            "Dashboard sẽ không nhận dữ liệu realtime từ engine.")

        self.manager = ManagerAgent(self.task_queue, self)
        self.engine  = CrewAIEngine(orchestrator=self)

    def start_system(self):
        self.log_to_ui("🔌 Orchestrator V4 trực tuyến!")
        self.log_to_ui("👆 Nhập mục tiêu → Lập kế hoạch → Review → Chạy")

    # ----------------------------------------------------------
    # GIAI ĐOẠN 1: Lập kế hoạch
    # ----------------------------------------------------------
    def dispatch_big_goal(self, big_goal: str, images=None):
        """Gọi Manager AI lập kế hoạch — KHÔNG chạy agent ngay"""
        self.log_to_ui(f"📥 Goal: {big_goal[:60]}...")
        threading.Thread(
            target=self._make_plan_only,
            args=(big_goal, images or []),
            daemon=True
        ).start()

    def _make_plan_only(self, big_goal: str, images: list):
        """Chỉ lập kế hoạch, hiện lên UI để review"""
        self.log_to_ui("🧠 Manager đang thiết kế cấu trúc project...")
        self.manager.make_plan(big_goal)
        # Plan tự động hiện lên dashboard qua update_plan_to_ui()
        # Dashboard chuyển sang Stage 2 (Review)

    # ----------------------------------------------------------
    # GIAI ĐOẠN 3: Chạy plan đã được review/chỉnh sửa
    # ----------------------------------------------------------
    def run_edited_plan(self, edited_plan: list):
        """
        Nhận plan đã được user review và chỉnh sửa từ Dashboard.
        Đưa thẳng vào engine — bỏ qua bước lập kế hoạch lại.
        """
        self.log_to_ui(f"🚀 Chạy plan đã review: {len(edited_plan)} tasks")

        # Log cấu trúc files sẽ tạo
        coders = [t for t in edited_plan if t.get("target_role")=="Coder"]
        if coders:
            files = [t.get("filename","?") for t in coders]
            self.log_to_ui(f"📁 Files sẽ tạo: {', '.join(files)}")

        # Chạy engine với plan đã chỉnh sửa
        self.engine.run_goal(
            big_goal  = "User-reviewed plan",
            task_plan = edited_plan,
            images    = [],
        )

    # ----------------------------------------------------------
    def request_stop(self):
        self.engine.request_stop()
        self.log_to_ui("🛑 Đã ngắt engine!")

    # ----------------------------------------------------------
    # ĐĂNG KÝ ĐỘI NGŨ ĐÃ TRIỂN KHAI TỪ TAB MEMBER
    # ----------------------------------------------------------
    def register_deployed_team(self, bridge):
        """
        Gọi từ NodeManager.deploy_team() (tab/member/node_manager.py) NGAY
        SAU KHI MemberBridge.build_crew_from_chart() đã tạo xong list Agent
        CrewAI thật từ sơ đồ bong bóng.

        Việc này KHÁC với spawn_agent_on_demand() ở trên — hàm đó chỉ giả
        lập UI (sinh agent_id ngẫu nhiên, không lưu Agent thật). Hàm này:
          1. Lưu từng Agent THẬT vào self.active_agents (trước đây dict
             này không được ai ghi vào cả).
          2. Dùng thẳng node_id của bubble làm agent_id -> ỔN ĐỊNH, không
             random như spawn_agent_on_demand(), nên có thể tra cứu lại
             đúng bubble nào tương ứng Agent nào sau này.
          3. Đẩy lên bảng Agent ở Dashboard/Monitor (nếu 2 UI đó có sẵn
             các hàm add_new_agent_to_table / upsert_agent).

        ⚠️ GIỚI HẠN QUAN TRỌNG (đọc kỹ trước khi coi đây là "đã chạy thật"):
        Hàm này CHỈ đăng ký Agent vào bộ nhớ + UI. CrewAIEngine (core/
        engines/crewai/, chưa được cung cấp cho tôi) khi chạy
        run_edited_plan()/engine.run_goal() vẫn TỰ TẠO Agent riêng theo
        target_role ("Researcher"/"Coder") đọc từ plan — hoàn toàn độc lập
        với sơ đồ Member, KHÔNG dùng lại các Agent vừa đăng ký ở đây.
        Muốn engine dùng ĐÚNG Agent đã cấu hình tool/LLM thủ công ở Member
        (thay vì tự tạo Agent mặc định), cần sửa thêm trong
        core/engines/crewai/ để nó nhận active_agents/agents_by_node_id
        làm nguồn Agent thay vì tự khởi tạo — gửi kèm file đó nếu bạn
        muốn nối tiếp bước này.
        """
        if not bridge.agents_by_node_id:
            self.log_to_ui("⚠️ Không có Agent nào để đăng ký (sơ đồ Member đang trống).")
            return {}

        from tab.member import theme

        registered = {}
        for node_id, agent in bridge.agents_by_node_id.items():
            node = bridge.node_manager.nodes.get(node_id)
            if node is None:
                continue

            agent_id = node_id
            agent_name = node.name
            role_label = theme.map_role_to_real(node.role) or theme.ROLE_LABELS.get(node.role, node.role)

            self.active_agents[agent_id] = {
                "agent": agent,       # instance crewai.Agent thật
                "node_id": node_id,
                "name": agent_name,
                "role": role_label,
            }
            registered[agent_id] = agent

            if self.ui_dashboard and hasattr(self.ui_dashboard, "add_new_agent_to_table"):
                self.ui_dashboard.after(
                    0, lambda a=agent_id, n=agent_name, r=role_label:
                    self.ui_dashboard.add_new_agent_to_table(a, n, r, "🟢 Đã đăng ký (Member)"))
            if self.ui_monitor and hasattr(self.ui_monitor, "upsert_agent"):
                self.ui_monitor.after(
                    0, lambda a=agent_id, n=agent_name, r=role_label:
                    self.ui_monitor.upsert_agent(a, n, r, status="waiting"))

        self.log_to_ui(
            f"📋 Đã đăng ký {len(registered)} Agent từ sơ đồ Member vào "
            f"Orchestrator.active_agents. (Engine thật vẫn CHƯA dùng lại "
            f"các Agent này khi chạy plan — xem docstring register_deployed_team.)"
        )
        return registered

    def spawn_agent_on_demand(self, role: str):
        agent_id   = f"A{random.randint(10,99)}"
        agent_name = f"CrewAI-{role}-{agent_id}"
        self.log_to_ui(f"➕ Tạo: {agent_name}")
        if self.ui_dashboard:
            self.ui_dashboard.add_new_agent_to_table(
                agent_id, agent_name, role, "🟢 Đang đợi lệnh...")
        if self.ui_monitor:
            self.ui_monitor.after(0, lambda: self.ui_monitor.upsert_agent(
                agent_id, agent_name, role, status="waiting"))

    def update_agent_role(self, agent_id: str, new_role: str):
        self.log_to_ui(f"✏️ Agent {agent_id} → {new_role}")

    def log_to_ui(self, message: str):
        if self.ui_dashboard and hasattr(self.ui_dashboard, "append_log"):
            self.ui_dashboard.after(0,
                lambda: self.ui_dashboard.append_log(message))

    def update_plan_to_ui(self, task_list: list):
        if self.ui_dashboard and hasattr(self.ui_dashboard, "update_plan_table"):
            self.ui_dashboard.after(0,
                lambda: self.ui_dashboard.update_plan_table(task_list))

    def update_agent_status_to_ui(self, agent_id: str, status: str):
        if self.ui_dashboard and hasattr(self.ui_dashboard, "update_agent_status"):
            self.ui_dashboard.after(0,
                lambda: self.ui_dashboard.update_agent_status(agent_id, status))