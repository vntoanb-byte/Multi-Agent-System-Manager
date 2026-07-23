"""
NodeManager — "bộ nào" quản lý toàn bộ bong bóng (BubbleNode) trên canvas:
  - lưu danh sách node + quan hệ báo cáo (parent -> children)
  - vẽ & cập nhật đường nối khi bong bóng di chuyển
  - chạy vòng lặp animation trôi nổi
  - thêm / xóa bong bóng
Tách riêng khỏi member_view.py để dễ bảo trì: mỗi khi thêm 1 bong bóng mới,
toàn bộ logic (tạo node, nối dây, layout) đều nằm gọn trong file này.
"""
import json
import math
import os
import time
from tkinter import messagebox

from tab.member.bubble_node import BubbleNode
from tab.member.member_bridge import MemberBridge
from tab.member import theme
from tab.team_bridge import TEAM_CHART_FILE, has_pending_plan, load_chart


class NodeManager:
    def __init__(self, canvas, orchestrator=None):
        self.canvas = canvas
        self.orchestrator = orchestrator  # Orchestrator thật, gán qua set_orchestrator()
                                            # nếu app chính chưa truyền sẵn lúc khởi tạo.
        self.nodes = {}          # node_id -> BubbleNode
        self.connections = []    # list[(parent_id, child_id)]
        self._conn_lines = {}    # (parent_id, child_id) -> canvas line id
        self._animating = False
        self._selected_id = None
        self.zoom_level = 1.0
        self._space_held = False

        # canvas cần biết gọi ngược về manager khi 1 bubble được chọn / kéo
        self.canvas.on_bubble_selected = self.select_node
        self.canvas.on_bubble_moved = self._on_node_moved
        # menu ngữ cảnh chuột trái trên bubble ("⚙️ Cài đặt" / "🗑️ Xóa")
        self.canvas.on_bubble_context_action = self._handle_context_action

        # Cầu nối 2 chiều với CrewAI thật — xem tab/member/member_bridge.py
        self.bridge = MemberBridge(self)
        self.bridge.attach_to_event_bus()

        self._setup_zoom_and_pan()

    # ------------------------------------------------------------------ #
    # THÊM / XÓA NODE
    # ------------------------------------------------------------------ #
    def add_node(self, name, role="employee", parent_id=None, x=None, y=None):
        if x is None or y is None:
            x, y = self._suggest_position(parent_id)

        node = BubbleNode(self.canvas, x, y, name, role=role, parent_id=parent_id)
        self.nodes[node.id] = node

        if parent_id and parent_id in self.nodes:
            self.connections.append((parent_id, node.id))
            self._draw_connection(parent_id, node.id)

        self.canvas.tag_raise("bubble")
        if hasattr(self.canvas, "on_chart_changed"):
            self.canvas.on_chart_changed()
        return node

    def remove_node(self, node_id):
        if node_id not in self.nodes:
            return
        # xóa các đường nối liên quan (là cha hoặc là con)
        remaining = []
        for (p, c) in self.connections:
            if p == node_id or c == node_id:
                line = self._conn_lines.pop((p, c), None)
                if line:
                    self.canvas.delete(line)
                # nếu node bị xóa là cha -> các con mồ côi được gắn lên ông (grandparent)
                if p == node_id and c != node_id:
                    grandparent = self.nodes[node_id].parent_id
                    if grandparent and grandparent in self.nodes:
                        self.nodes[c].parent_id = grandparent
                        remaining.append((grandparent, c))
                        self._draw_connection(grandparent, c)
            else:
                remaining.append((p, c))
        self.connections = remaining

        self.nodes[node_id].destroy()
        del self.nodes[node_id]
        if self._selected_id == node_id:
            self._selected_id = None
        if hasattr(self.canvas, "on_chart_changed"):
            self.canvas.on_chart_changed()

    def rename_node(self, node_id, new_name):
        if node_id in self.nodes:
            self.nodes[node_id].rename(new_name)

    # ------------------------------------------------------------------ #
    # CHỌN NODE (để gán tool từ sidebar)
    # ------------------------------------------------------------------ #
    def select_node(self, node_id):
        if self._selected_id and self._selected_id in self.nodes:
            self.nodes[self._selected_id].set_selected(False)
        self._selected_id = node_id
        if node_id in self.nodes:
            self.nodes[node_id].set_selected(True)
        if hasattr(self.canvas, "on_selection_changed"):
            self.canvas.on_selection_changed(self.nodes.get(node_id))

    def get_selected(self):
        return self.nodes.get(self._selected_id)

    def _handle_context_action(self, node_id, action):
        """Gọi từ BubbleNode khi người dùng chọn mục trong menu chuột trái."""
        node = self.nodes.get(node_id)
        if not node:
            return

        if action == "settings":
            if hasattr(self.canvas, "on_open_settings"):
                self.canvas.on_open_settings(node)

        elif action == "delete":
            confirm = messagebox.askyesno(
                "Xóa nhân sự",
                f"Xóa '{node.name}' khỏi sơ đồ?\n"
                f"(Các nhân sự báo cáo trực tiếp cho người này sẽ được "
                f"chuyển lên cấp trên kế tiếp.)",
                parent=self.canvas,
            )
            if not confirm:
                return
            was_selected = (self._selected_id == node_id)
            self.remove_node(node_id)
            if was_selected and hasattr(self.canvas, "on_selection_changed"):
                self.canvas.on_selection_changed(None)

    def assign_tool_to_selected(self, tool_name):
        node = self.get_selected()
        if node:
            node.add_tool(tool_name)
            return True
        return False

    # ------------------------------------------------------------------ #
    # ĐƯỜNG NỐI
    # ------------------------------------------------------------------ #
    def _draw_connection(self, parent_id, child_id):
        p, c = self.nodes[parent_id], self.nodes[child_id]
        line = self.canvas.create_line(
            p.x, p.y, c.x, c.y,
            fill=theme.CONN_REPORT_COLOR, width=1.6, arrow="last",
            arrowshape=(8, 10, 4), smooth=True,
            tags=("connection",),
        )
        self.canvas.tag_lower(line)
        self._conn_lines[(parent_id, child_id)] = line

    def _on_node_moved(self, node_id):
        for (p, c), line in self._conn_lines.items():
            if p == node_id or c == node_id:
                pn, cn = self.nodes[p], self.nodes[c]
                self.canvas.coords(line, pn.x, pn.y, cn.x, cn.y)

    def redraw_all_connections(self):
        for (p, c) in self.connections:
            self._on_node_moved(p)

    def pulse_connection(self, parent_id, child_id, duration_ms=900, steps=6):
        """
        Làm đường nối giữa parent_id -> child_id "sáng lên" trong chốc lát,
        gọi khi CrewAI thật phát TASK_ASSIGNED (Manager giao việc cho Nhân viên...).
        Nếu đường nối đảo chiều (child_id, parent_id) mới tồn tại thì vẫn tìm ra.
        """
        line = self._conn_lines.get((parent_id, child_id)) or self._conn_lines.get((child_id, parent_id))
        if not line:
            return

        original_fill = theme.CONN_REPORT_COLOR
        original_width = 1.6
        step_delay = max(1, duration_ms // (steps * 2))

        def _pulse(i=0, growing=True):
            if i >= steps:
                self.canvas.itemconfig(line, fill=original_fill, width=original_width)
                return
            fill = theme.CONN_PULSE_COLOR if growing else original_fill
            width = 3.5 if growing else original_width
            self.canvas.itemconfig(line, fill=fill, width=width)
            self.canvas.after(step_delay, lambda: _pulse(i + 1, not growing))

        _pulse()

    # ------------------------------------------------------------------ #
    # GỢI Ý VỊ TRÍ KHI THÊM NODE MỚI (tự sắp xếp quanh cha)
    # ------------------------------------------------------------------ #
    def _suggest_position(self, parent_id):
        w = max(self.canvas.winfo_width(), 800)
        h = max(self.canvas.winfo_height(), 600)

        if not parent_id or parent_id not in self.nodes:
            # chưa có cha -> đặt giữa canvas, hơi lệch để khỏi chồng lên node cũ
            return w / 2 + (len(self.nodes) % 3) * 40, h / 2 + (len(self.nodes) % 3) * 20

        parent = self.nodes[parent_id]
        siblings = [c for (p, c) in self.connections if p == parent_id]
        n = len(siblings)
        angle = math.pi / 2 + (n * 0.9 - (n) * 0.45)  # tỏa xuống dưới quanh cha
        radius_dist = 170
        x = parent.x + radius_dist * math.cos(angle) * 0.6 + (n * 90 - 90)
        y = parent.y + 150
        return max(60, min(w - 60, x)), max(60, min(h - 60, y))

    # ------------------------------------------------------------------ #
    # VÒNG LẶP ANIMATION (trôi nổi nhẹ như bong bóng bay)
    # ------------------------------------------------------------------ #
    def start_animation(self, interval_ms=40):
        if self._animating:
            return
        self._animating = True
        self._t0 = time.time()
        self._animate_loop(interval_ms)

    def stop_animation(self):
        self._animating = False

    def _animate_loop(self, interval_ms):
        if not self._animating:
            return
        t = time.time() - self._t0
        for node in list(self.nodes.values()):
            node.idle_step(t)
        self.redraw_all_connections()
        self.canvas.after(interval_ms, self._animate_loop, interval_ms)

    # ------------------------------------------------------------------ #
    # ZOOM (Ctrl + lăn chuột) & PAN (giữ Space + kéo trái, hoặc kéo chuột
    # giữa) trên canvas sơ đồ.
    # ------------------------------------------------------------------ #
    def _setup_zoom_and_pan(self):
        # Vùng cuộn lớn hơn khung nhìn hiện tại để có chỗ mà "pan" tới.
        self.canvas.configure(scrollregion=(-3000, -3000, 6000, 6000))

        # -- Pan bằng phím Space + kéo chuột trái --
        root = self.canvas.winfo_toplevel()
        root.bind("<KeyPress-space>", self._on_space_press, add="+")
        root.bind("<KeyRelease-space>", self._on_space_release, add="+")
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_pan_start, add="+")
        self.canvas.bind("<B1-Motion>", self._on_canvas_pan_drag, add="+")

        # -- Pan bằng chuột giữa (không cần giữ phím) --
        self.canvas.bind("<ButtonPress-2>", self._on_canvas_pan_start)
        self.canvas.bind("<B2-Motion>", self._on_canvas_pan_drag)

        # -- Zoom bằng Ctrl + lăn chuột (Windows/Mac dùng MouseWheel,
        #    Linux/X11 dùng Button-4/Button-5) --
        self.canvas.bind("<Control-MouseWheel>", self._on_zoom_wheel)
        self.canvas.bind("<Control-Button-4>", self._on_zoom_wheel)
        self.canvas.bind("<Control-Button-5>", self._on_zoom_wheel)

    def _on_space_press(self, _event):
        self._space_held = True
        self.canvas.configure(cursor="fleur")

    def _on_space_release(self, _event):
        self._space_held = False
        self.canvas.configure(cursor="arrow")

    def _on_canvas_pan_start(self, event):
        # Chuột giữa (num=2) luôn pan; chuột trái chỉ pan khi đang giữ Space
        if event.num == 2 or self._space_held:
            self.canvas.scan_mark(event.x, event.y)

    def _on_canvas_pan_drag(self, event):
        if getattr(event, "num", None) == 2 or self._space_held:
            self.canvas.scan_dragto(event.x, event.y, gain=1)

    def _on_zoom_wheel(self, event):
        delta = getattr(event, "delta", 0)
        if delta == 0:
            delta = 120 if getattr(event, "num", None) == 4 else -120
        factor = theme.ZOOM_STEP if delta > 0 else (1 / theme.ZOOM_STEP)
        self.zoom(factor, event.x, event.y)

    def zoom(self, factor, screen_x, screen_y):
        """Phóng to/thu nhỏ toàn bộ sơ đồ quanh điểm (screen_x, screen_y)."""
        new_level = self.zoom_level * factor
        if new_level < theme.ZOOM_MIN or new_level > theme.ZOOM_MAX:
            return
        self.zoom_level = new_level

        cx = self.canvas.canvasx(screen_x)
        cy = self.canvas.canvasy(screen_y)
        self.canvas.scale("bubble", cx, cy, factor, factor)
        self.canvas.scale("connection", cx, cy, factor, factor)

        for node in self.nodes.values():
            node.x = cx + (node.x - cx) * factor
            node.y = cy + (node.y - cy) * factor
            node._base_x = cx + (node._base_x - cx) * factor
            node._base_y = cy + (node._base_y - cy) * factor
            node.radius *= factor

        self.redraw_all_connections()

    def reset_zoom(self):
        """Đưa mức zoom về 100%, giữ tâm màn hình hiện tại làm điểm gốc."""
        if self.zoom_level == 1.0:
            return
        w = max(self.canvas.winfo_width(), 800)
        h = max(self.canvas.winfo_height(), 600)
        self.zoom(1.0 / self.zoom_level, w / 2, h / 2)

    # ------------------------------------------------------------------ #
    # TỰ SẮP XẾP (Auto Organize) — xếp lại toàn bộ sơ đồ theo dạng cây
    # ------------------------------------------------------------------ #
    def auto_organize(self):
        if not self.nodes:
            return

        w = max(self.canvas.winfo_width(), 1000)

        children_map = {}
        for pid, cid in self.connections:
            if pid in self.nodes and cid in self.nodes:
                children_map.setdefault(pid, []).append(cid)

        roots = [n.id for n in self.nodes.values()
                 if not n.parent_id or n.parent_id not in self.nodes]

        levels = {}
        visited = set()
        queue = [(rid, 0) for rid in roots]
        while queue:
            nid, depth = queue.pop(0)
            if nid in visited:
                continue
            visited.add(nid)
            levels.setdefault(depth, []).append(nid)
            for cid in children_map.get(nid, []):
                if cid not in visited:
                    queue.append((cid, depth + 1))

        # Node mồ côi / vòng lặp bất thường -> xếp ở cấp 0
        for nid in self.nodes:
            if nid not in visited:
                levels.setdefault(0, []).append(nid)

        for depth, ids in levels.items():
            y = theme.TREE_TOP_MARGIN + depth * theme.TREE_LEVEL_GAP_Y
            n = len(ids)
            if n == 1:
                xs = [w / 2]
            else:
                spacing = min(190, max(120, (w - 200) / (n - 1)))
                start_x = w / 2 - spacing * (n - 1) / 2
                xs = [start_x + i * spacing for i in range(n)]
            for nid, x in zip(ids, xs):
                self.nodes[nid].set_base_position(x, y)

        self.redraw_all_connections()

    # ------------------------------------------------------------------ #
    # TIỆN ÍCH
    # ------------------------------------------------------------------ #
    def all_names(self):
        return [(nid, n.name, n.role) for nid, n in self.nodes.items()]

    def clear(self):
        for node_id in list(self.nodes.keys()):
            self.remove_node(node_id)

    # ------------------------------------------------------------------ #
    # SAVE / LOAD SƠ ĐỒ RA JSON
    # ------------------------------------------------------------------ #
    def export_chart(self) -> dict:
        return {
            "nodes": [
                {
                    "id": n.id,
                    "name": n.name,
                    "role": n.role,
                    "tools": n.tools,
                    "x": n._base_x,
                    "y": n._base_y,
                    "parent_id": n.parent_id,
                    "llm_model": n.llm_model,
                    "temperature": n.temperature,
                    "system_prompt": n.system_prompt,
                }
                for n in self.nodes.values()
            ],
            "connections": self.connections,
        }

    def save_chart_to_file(self, filepath: str):
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.export_chart(), f, ensure_ascii=False, indent=2)

    def import_chart(self, data: dict):
        """
        Nạp lại sơ đồ từ dict (đã export_chart trước đó). Xóa sạch sơ đồ
        hiện tại trước khi nạp.
        """
        self.clear()

        id_remap = {}  # id cũ trong file -> node thật vừa tạo
        remaining = list(data.get("nodes", []))
        remaining.sort(key=lambda n: 0 if not n.get("parent_id") else 1)

        for n in remaining:
            old_parent = n.get("parent_id")
            new_parent_id = id_remap.get(old_parent, old_parent)
            node = self.add_node(
                name=n["name"], role=n.get("role", "employee"),
                parent_id=new_parent_id if new_parent_id in self.nodes else None,
                x=n.get("x"), y=n.get("y"),
            )
            for t in n.get("tools", []):
                node.add_tool(t)
            node.set_llm_model(n.get("llm_model", node.llm_model))
            node.set_temperature(n.get("temperature", node.temperature))
            node.set_system_prompt(n.get("system_prompt", node.system_prompt))
            id_remap[n["id"]] = node.id

    def load_chart_from_file(self, filepath: str):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.import_chart(data)

    # ------------------------------------------------------------------ #
    # NẠP KẾ HOẠCH DO DASHBOARD SINH RA
    # ------------------------------------------------------------------ #
    def has_dashboard_plan(self, filepath: str = None) -> bool:
        """Có sơ đồ nào Dashboard vừa tạo đang chờ nạp không?"""
        return has_pending_plan(filepath or TEAM_CHART_FILE)

    def load_plan_from_dashboard(self, filepath: str = None) -> dict:
        """
        Đọc file JSON do Dashboard/ManagerAgent tạo ra và vẽ lại sơ đồ.
        """
        filepath = filepath or TEAM_CHART_FILE
        if not os.path.exists(filepath):
            raise FileNotFoundError(
                "Chưa có kế hoạch nào từ Dashboard. Hãy sang tab Dashboard, "
                "nhập mục tiêu rồi bấm '📋 LẬP KẾ HOẠCH' trước."
            )
        data = load_chart(filepath)
        self.import_chart(data)
        return data.get("meta", {})

    # ------------------------------------------------------------------ #
    # GẮN ORCHESTRATOR THẬT (nếu MemberView khởi tạo NodeManager trước khi
    # biết Orchestrator, gọi hàm này sau để bổ sung tham chiếu)
    # ------------------------------------------------------------------ #
    def set_orchestrator(self, orchestrator):
        self.orchestrator = orchestrator

    # ------------------------------------------------------------------ #
    # TRIỂN KHAI ĐỘI NGŨ THẬT (gọi từ nút "🚀 Triển khai Đội ngũ")
    # ------------------------------------------------------------------ #
    def deploy_team(self):
        """
        Sơ đồ hiện tại -> danh sách Agent CrewAI thật (qua bridge). Nếu có
        tham chiếu Orchestrator thật (self.orchestrator), ĐĂNG KÝ luôn các
        Agent này vào Orchestrator.active_agents + bảng theo dõi Agent ở
        Dashboard/Monitor (xem Orchestrator.register_deployed_team()).
        Nếu chưa có orchestrator, hành vi y hệt trước đây: chỉ tạo Agent để
        kiểm tra tool/LLM rồi trả về, không đăng ký ở đâu cả.
        """
        agents = self.bridge.build_crew_from_chart()
        if self.orchestrator is not None and hasattr(self.orchestrator, "register_deployed_team"):
            self.orchestrator.register_deployed_team(self.bridge)
        return agents