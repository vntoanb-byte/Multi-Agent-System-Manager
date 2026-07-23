# tab/member_view.py
"""
Màn hình "Member" — hiển thị TOÀN CỤC đội ngũ AI Agent dưới dạng sơ đồ tổ
chức kiểu bong bóng (giống ý tưởng ảnh mẫu), có thể kéo thả, trôi nổi nhẹ
như bóng bay, và gán tool (trong số 109 tool crewai-tools) cho từng bong bóng.

File này CHỈ LÀM NHIỆM VỤ LẮP RÁP giao diện — toàn bộ logic chi tiết được
tách ra các file riêng trong package tab/member/ để dễ bảo trì.
"""
import os
import tkinter as tk
from tkinter import messagebox, filedialog

from tab.config import BG_DARK, TEXT_PRI, ACCENT_BLUE
from tab.member import theme
from tab.member.node_manager import NodeManager
from tab.member.tools_sidebar import ToolsSidebar
from tab.member.add_member_dialog import AddMemberDialog
from tab.member.bubble_settings_dialog import BubbleSettingsDialog

# Thư mục mặc định để Lưu/Tải sơ đồ (.json) — nằm cạnh package tab/member/.
CHARTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "member_store")


class MemberView(tk.Frame):
    def __init__(self, parent, controller=None, orchestrator=None):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        # Ưu tiên orchestrator truyền trực tiếp; nếu không có, thử lấy từ
        # controller (app chính) qua thuộc tính .orchestrator nếu tồn tại.
        # Có thể vẫn là None nếu app chính chưa nối gì cả -> deploy_team()
        # vẫn chạy được, chỉ là không đăng ký Agent với Orchestrator.
        self.orchestrator = orchestrator or getattr(controller, "orchestrator", None)

        self._build_top_bar()
        self._build_body()

        # NodeManager cần canvas đã tồn tại trước khi khởi tạo
        self.node_manager = NodeManager(self.canvas, orchestrator=self.orchestrator)
        self.canvas.on_selection_changed = self._on_selection_changed
        self.canvas.on_chart_changed = self._update_empty_state
        self.canvas.on_open_settings = self._open_settings_dialog
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # sidebar cần node_manager để biết gán tool cho ai
        self.sidebar = ToolsSidebar(self.body, self.node_manager)
        self.sidebar.pack(side="left", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self._sidebar_visible = True

        # Khởi động với Canvas TRỐNG
        self._empty_state_id = None
        self._update_empty_state()
        self.node_manager.start_animation()

    # ------------------------------------------------------------------ #
    # KHUNG TRÊN: tiêu đề + các nút thao tác
    # ------------------------------------------------------------------ #
    def _build_top_bar(self):
        top = tk.Frame(self, bg=BG_DARK, height=54)
        top.pack(fill="x", side="top")
        top.pack_propagate(False)

        tk.Label(
            top, text="🌐 Sơ đồ tổ chức Đội ngũ AI Agent", bg=BG_DARK,
            fg=TEXT_PRI, font=("Helvetica", 15, "bold"),
        ).pack(side="left", padx=16)

        self._sidebar_toggle_btn = tk.Button(
            top, text="🧰 Ẩn Tool", bg=theme.BG_BTN, fg=TEXT_PRI,
            relief="flat", bd=0, padx=12, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._toggle_sidebar,
        )
        self._sidebar_toggle_btn.pack(side="left", padx=(0, 8))

        tk.Button(
            top, text="🌳 Tự sắp xếp", bg=theme.BG_BTN, fg=TEXT_PRI,
            relief="flat", bd=0, padx=12, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._on_auto_organize,
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            top, text="🔎 100%", bg=theme.BG_BTN, fg=TEXT_PRI,
            relief="flat", bd=0, padx=12, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._on_reset_zoom,
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            top, text="＋ Thêm Quản lý / Nhân viên", bg=ACCENT_BLUE, fg=TEXT_PRI,
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._open_add_dialog,
        ).pack(side="right", padx=16)

        tk.Button(
            top, text="🚀 Triển khai Đội ngũ", bg="#3DDC97", fg="#0b1f16",
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._on_deploy_team,
        ).pack(side="right", padx=(0, 8))

        # --- NÚT BỔ SUNG: Nạp từ Dashboard ---
        tk.Button(
            top, text="📥 Nạp từ Dashboard", bg="#8e44ad", fg=TEXT_PRI,
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._on_load_from_dashboard,
        ).pack(side="right", padx=(0, 8))

        tk.Button(
            top, text="📂 Tải sơ đồ", bg=theme.BG_BTN, fg=TEXT_PRI,
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._on_load_chart,
        ).pack(side="right", padx=(0, 8))

        tk.Button(
            top, text="💾 Lưu sơ đồ", bg=theme.BG_BTN, fg=TEXT_PRI,
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
            font=("Helvetica", 9, "bold"),
            command=self._on_save_chart,
        ).pack(side="right", padx=(0, 8))

    # ------------------------------------------------------------------ #
    # KHUNG THÂN: sidebar (trái) + canvas sơ đồ (phải)
    # ------------------------------------------------------------------ #
    def _build_body(self):
        self.body = tk.Frame(self, bg=BG_DARK)
        self.body.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(
            self.body, bg=theme.CANVAS_BG, highlightthickness=0,
        )

    # ------------------------------------------------------------------ #
    def _open_add_dialog(self):
        AddMemberDialog(self, self.node_manager, on_added=self._after_added)

    # ------------------------------------------------------------------ #
    # GẮN ORCHESTRATOR THẬT SAU KHI MEMBERVIEW ĐÃ DỰNG XONG
    # ------------------------------------------------------------------ #
    def set_orchestrator(self, orchestrator):
        """
        main.py tạo TẤT CẢ frame (bao gồm MemberView) TRƯỚC KHI Orchestrator
        tồn tại (Orchestrator được khởi tạo sau vòng lặp tạo frame, vì nó
        cần dashboard_page làm tham số). Vì vậy lúc __init__ chạy,
        getattr(controller, "orchestrator", None) luôn trả None.

        Gọi hàm này NGAY SAU KHI Orchestrator được tạo trong main.py — y hệt
        cách main.py đã làm với dashboard_page.set_orchestrator(...) — để
        gắn lại tham chiếu thật, đồng thời truyền tiếp xuống NodeManager
        (nơi thực sự dùng orchestrator khi bấm "🚀 Triển khai Đội ngũ").
        """
        self.orchestrator = orchestrator
        if hasattr(self, "node_manager"):
            self.node_manager.set_orchestrator(orchestrator)

    def _on_deploy_team(self):
        """
        Bấm "🚀 Triển khai Đội ngũ": đọc sơ đồ hiện tại -> tạo Agent CrewAI
        thật qua MemberBridge -> nếu có Orchestrator thật, ĐĂNG KÝ luôn các
        Agent này vào Orchestrator.active_agents + bảng theo dõi Agent.

        ⚠️ Đăng ký KHÁC với "engine thật sự dùng Agent này khi chạy plan".
        Xem docstring Orchestrator.register_deployed_team() để biết rõ
        giới hạn hiện tại (engine vẫn tự tạo Agent riêng theo plan).
        """
        try:
            agents = self.node_manager.deploy_team()
        except Exception as exc:
            messagebox.showerror("Không thể triển khai", str(exc), parent=self)
            return

        if self.orchestrator is not None:
            messagebox.showinfo(
                "Đã triển khai & đăng ký",
                f"Đã tạo {len(agents)} Agent CrewAI từ sơ đồ và ĐĂNG KÝ với "
                f"Orchestrator (xem bảng Agent ở Dashboard/Monitor).\n\n"
                f"⚠️ Engine thật (core/engines/crewai/) vẫn tự tạo Agent riêng "
                f"theo plan khi chạy — muốn engine dùng ĐÚNG các Agent này cần "
                f"sửa thêm trong engine (chưa có file đó để tôi sửa cùng).",
                parent=self,
            )
        else:
            messagebox.showwarning(
                "Đã tạo Agent (CHƯA đăng ký Orchestrator)",
                f"Đã tạo thử {len(agents)} Agent CrewAI từ sơ đồ (kiểm tra tool/LLM OK), "
                f"nhưng MemberView này chưa nhận được tham chiếu Orchestrator thật "
                f"nên KHÔNG đăng ký được — các Agent vừa tạo sẽ bị huỷ ngay sau "
                f"khi đóng hộp thoại này.\n\n"
                f"👉 Sửa chỗ khởi tạo MemberView(...) trong app chính, truyền thêm "
                f"orchestrator=<instance Orchestrator thật> để bật tính năng này.",
                parent=self,
            )

    def _after_added(self, node):
        self.node_manager.select_node(node.id)

    # ------------------------------------------------------------------ #
    # 📥 NẠP KẾ HOẠCH TỪ DASHBOARD (GỬI QUA FILE JSON)
    # ------------------------------------------------------------------ #
    def _on_load_from_dashboard(self):
        """Đọc kế hoạch JSON do Dashboard gửi sang và cập nhật sơ đồ bong bóng."""
        if not self.node_manager.has_dashboard_plan():
            messagebox.showwarning(
                "Chưa có kế hoạch",
                "Chưa tìm thấy kế hoạch nào được tạo từ Dashboard!\n\n"
                "Hãy sang tab Dashboard, nhập mục tiêu rồi bấm '📋 LẬP KẾ HOẠCH' hoặc "
                "'📤 Gửi đội ngũ sang Member' trước.",
                parent=self,
            )
            return

        if self.node_manager.nodes:
            confirm = messagebox.askyesno(
                "Xác nhận thay thế",
                "Sơ đồ hiện tại trên màn hình sẽ bị THAY THẾ hoàn toàn bởi "
                "kế hoạch mới từ Dashboard. Bạn có chắc muốn tiếp tục?",
                parent=self,
            )
            if not confirm:
                return

        try:
            meta = self.node_manager.load_plan_from_dashboard()
            goal = meta.get("goal", "Không xác định")

            # Reset lại trạng thái chọn & watermark
            if hasattr(self.canvas, "on_selection_changed"):
                self.canvas.on_selection_changed(None)
            self._update_empty_state()

            # Tự sắp xếp lại cây cho cân đối
            self.node_manager.auto_organize()

            messagebox.showinfo(
                "Thành công",
                f"Đã nạp thành công sơ đồ đội ngũ từ Dashboard!\n\n🎯 Mục tiêu: {goal}",
                parent=self,
            )
        except Exception as exc:
            messagebox.showerror("Không thể nạp kế hoạch", str(exc), parent=self)

    # ------------------------------------------------------------------ #
    # 💾 LƯU / 📂 TẢI SƠ ĐỒ RA FILE JSON
    # ------------------------------------------------------------------ #
    def _on_save_chart(self):
        if not self.node_manager.nodes:
            messagebox.showwarning(
                "Sơ đồ đang trống",
                "Chưa có nhân sự nào trên sơ đồ để lưu.",
                parent=self,
            )
            return

        os.makedirs(CHARTS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            parent=self, initialdir=CHARTS_DIR, initialfile="so_do_agent.json",
            defaultextension=".json", filetypes=[("JSON", "*.json")],
            title="Lưu sơ đồ tổ chức",
        )
        if not path:
            return

        try:
            self.node_manager.save_chart_to_file(path)
        except Exception as exc:
            messagebox.showerror("Không thể lưu sơ đồ", str(exc), parent=self)
            return

        messagebox.showinfo("Đã lưu sơ đồ", f"Đã lưu vào:\n{path}", parent=self)

    def _on_load_chart(self):
        os.makedirs(CHARTS_DIR, exist_ok=True)
        path = filedialog.askopenfilename(
            parent=self, initialdir=CHARTS_DIR, filetypes=[("JSON", "*.json")],
            title="Tải sơ đồ tổ chức",
        )
        if not path:
            return

        if self.node_manager.nodes:
            confirm = messagebox.askyesno(
                "Tải sơ đồ",
                "Sơ đồ hiện tại trên màn hình sẽ bị THAY THẾ hoàn toàn bởi "
                "sơ đồ trong file đã chọn. Bạn có chắc muốn tiếp tục?",
                parent=self,
            )
            if not confirm:
                return

        try:
            self.node_manager.load_chart_from_file(path)
        except Exception as exc:
            messagebox.showerror("Không thể tải sơ đồ", str(exc), parent=self)
            return

        if hasattr(self.canvas, "on_selection_changed"):
            self.canvas.on_selection_changed(None)
        self._update_empty_state()
        messagebox.showinfo("Đã tải sơ đồ", f"Đã nạp sơ đồ từ:\n{path}", parent=self)

    def _on_selection_changed(self, node):
        if hasattr(self, "sidebar"):
            self.sidebar.on_selection_changed(node)

    def _open_settings_dialog(self, node):
        if node is None:
            return
        BubbleSettingsDialog(self, self.node_manager, node)

    # ------------------------------------------------------------------ #
    # 🧰 ẨN / HIỆN THANH CÔNG CỤ (109 TOOL)
    # ------------------------------------------------------------------ #
    def _toggle_sidebar(self):
        self._sidebar_visible = not self._sidebar_visible
        if self._sidebar_visible:
            self.canvas.pack_forget()
            self.sidebar.pack(side="left", fill="y")
            self.canvas.pack(side="left", fill="both", expand=True)
            self._sidebar_toggle_btn.configure(text="🧰 Ẩn Tool")
        else:
            self.sidebar.pack_forget()
            self._sidebar_toggle_btn.configure(text="🧰 Hiện Tool")

    # ------------------------------------------------------------------ #
    # 🌳 TỰ SẮP XẾP / 🔎 RESET ZOOM
    # ------------------------------------------------------------------ #
    def _on_auto_organize(self):
        if not self.node_manager.nodes:
            return
        self.node_manager.auto_organize()

    def _on_reset_zoom(self):
        self.node_manager.reset_zoom()

    # ------------------------------------------------------------------ #
    # TRẠNG THÁI CANVAS TRỐNG
    # ------------------------------------------------------------------ #
    def _update_empty_state(self):
        has_nodes = bool(self.node_manager.nodes)
        if has_nodes:
            if self._empty_state_id:
                self.canvas.delete(self._empty_state_id)
                self._empty_state_id = None
            return

        if self._empty_state_id:
            return

        w = max(self.canvas.winfo_width(), 1000)
        h = max(self.canvas.winfo_height(), 650)
        self._empty_state_id = self.canvas.create_text(
            w / 2, h / 2,
            text="Chưa có Agent nào trong hệ thống.\n"
                 "Bấm \"＋ Thêm Quản lý / Nhân viên\" hoặc \"📥 Nạp từ Dashboard\" để bắt đầu.",
            fill=theme.TEXT_SEC, font=("Helvetica", 13), justify="center",
            tags=("empty_state",),
        )

    def _on_canvas_resize(self, event):
        if self._empty_state_id:
            self.canvas.coords(self._empty_state_id, event.width / 2, event.height / 2)

    def _seed_demo_chart(self):
        self.canvas.update_idletasks()
        w = max(self.canvas.winfo_width(), 1000)
        h = max(self.canvas.winfo_height(), 650)

        director = self.node_manager.add_node(
            "Giám đốc", role="director", x=w / 2, y=110,
        )
        pm = self.node_manager.add_node(
            "Quản lý Dự án", role="manager", parent_id=director.id,
            x=w / 2, y=280,
        )
        hr = self.node_manager.add_node(
            "Quản lý Nhân sự", role="manager", parent_id=director.id,
            x=w / 2 - 260, y=200,
        )
        finance = self.node_manager.add_node(
            "Quản lý Tài chính", role="manager", parent_id=director.id,
            x=w / 2 + 260, y=200,
        )
        marketing = self.node_manager.add_node(
            "Quản lý Marketing", role="manager", parent_id=pm.id,
            x=w / 2 - 220, y=280,
        )
        sales = self.node_manager.add_node(
            "Quản lý Kinh doanh", role="manager", parent_id=pm.id,
            x=w / 2 + 220, y=280,
        )

        emp_x_start = w / 2 - 320
        for i in range(5):
            self.node_manager.add_node(
                f"Nhân viên {i + 1}", role="employee", parent_id=pm.id,
                x=emp_x_start + i * 160, y=460,
            )

        for node, tools in (
            (hr, ["ComposioTool"]),
            (finance, ["NL2SQLTool", "DatabricksQueryTool"]),
            (marketing, ["SerperDevTool", "DallETool"]),
            (sales, ["OxylabsAmazonProductScraperTool"]),
        ):
            for t in tools:
                node.add_tool(t)