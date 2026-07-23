# main.py
import tkinter as tk
from tab.config import BG_DARK, BG_TOPBAR, ACCENT_BLUE, ACCENT_GRN, TEXT_PRI, TEXT_SEC, BG_BTN

from tab.table_view import TableView   # FIX: đổi AddView → TableView
from tab.list_view import ListView
from tab.board_view import BoardView
from tab.member_view import MemberView
from tab.dashboard_view import DashboardView

# 🔌 IMPORT FILE TRUNG GIAN KẾT NỐI AI
from core.orchestrator import Orchestrator

# 🔌 IMPORT CẦU NỐI TELEMETRY — đẩy event CrewAI → TableView & ListView
from core.monitoring.telemetry_bridge import telemetry_bridge


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Multi-Agent System Manager")
        self.geometry("1280x800")
        self.resizable(True, True)
        self.configure(bg=BG_TOPBAR)
        
        self.container = tk.Frame(self, bg=BG_DARK)
        self.container.pack(fill="both", expand=True, side="bottom")
        
        self.frames = {}
        for F in (DashboardView, TableView, ListView, BoardView, MemberView):  # FIX: TableView thay vì AddView
            page_name = F.__name__
            frame = F(parent=self.container, controller=self)
            self.frames[page_name] = frame
            
        self._build_toolbar()

        # -----------------------------------------------------------------
        # 🔗 ĐẤU NỐI BỘ ĐIỀU PHỐI TRUNG GIAN (ORCHESTRATOR) VÀO HỆ THỐNG
        # -----------------------------------------------------------------
        # 1. Tìm ra trang Dashboard trong danh sách giao diện vừa tạo ở trên
        dashboard_page = self.frames["DashboardView"]
        
        # 2. Khởi tạo tổng đài trung gian và giao màn hình Dashboard cho nó quản lý
        self.orchestrator = Orchestrator(ui_dashboard=dashboard_page)
        
        # 3. Truyền ngược tổng đài trung gian lại cho Dashboard để nút bấm có thể gọi AI
        dashboard_page.set_orchestrator(self.orchestrator)

        # 3b. MemberView cũng được tạo TRƯỚC khi Orchestrator tồn tại (xem
        # vòng lặp tạo frame ở trên) — cùng lý do như Dashboard, phải gắn
        # lại SAU KHI Orchestrator đã có, nếu không nút "🚀 Triển khai Đội
        # ngũ" sẽ không đăng ký được Agent (xem MemberView.set_orchestrator).
        member_page = self.frames["MemberView"]
        member_page.set_orchestrator(self.orchestrator)

        # -----------------------------------------------------------------
        # 🔗 ĐẤU NỐI TELEMETRY BRIDGE VÀO CÁC MÀN HÌNH THEO DÕI (TABLE & LIST)
        # -----------------------------------------------------------------
        # Lấy trang TableView và ListView ra để thực hiện đấu nối dữ liệu từ Bridge
        table_page = self.frames["TableView"]
        list_page = self.frames["ListView"]
        
        # Đấu nối TableView như cũ
        telemetry_bridge.set_table_view(table_page)
        
        # 🔥 ĐẤU NỐI THÊM: Cho cầu nối Telemetry biết màn hình ListView ở đâu để đẩy Log/Diff vào
        # Lưu ý: Đảm bảo file telemetry_bridge.py của bạn đã được viết hàm set_list_view() 
        # Hoặc bạn có thể gán trực tiếp thuộc tính: telemetry_bridge.list_view = list_page
        if hasattr(telemetry_bridge, 'set_list_view'):
            telemetry_bridge.set_list_view(list_page)
        else:
            telemetry_bridge.list_view = list_page

        # 4. Phát lệnh kích hoạt hệ thống chạy ngầm
        self.orchestrator.start_system()
        
        # Mở ứng dụng lên hiển thị ngay màn hình Dashboard quản lý AI
        self.show_frame("DashboardView")

    def show_frame(self, page_name):
        for frame in self.frames.values():
            frame.pack_forget()
        self.frames[page_name].pack(fill="both", expand=True)

    def _build_toolbar(self):
        tb = tk.Frame(self, bg=BG_TOPBAR, height=44)
        tb.pack(fill="x", side="top", padx=12, pady=8)
        tb.pack_propagate(False)

        btn_configs = [
            ("📊 Quản Lý Hệ Thống", "DashboardView"),
            ("▦ Table",             "TableView"),
            ("≡ List",              "ListView"),
            ("⊞ Board",             "BoardView"),
            ("👤 Member",            "MemberView"),
        ]
        
        self.all_buttons = {}
        for label, view_name in btn_configs:
            is_active = (view_name == "DashboardView")
            bg = ACCENT_BLUE if is_active else BG_BTN
            
            btn = tk.Button(
                tb, text=label, bg=bg, fg=TEXT_PRI,
                activebackground=ACCENT_BLUE, activeforeground=TEXT_PRI,
                relief="flat", bd=0, padx=12, pady=6,
                font=("Helvetica", 9, "bold" if is_active else "normal"),
                cursor="hand2",
                command=lambda v=view_name, l=label: self._on_btn_click(v, l)
            )
            btn.pack(side="left", padx=3)
            self.all_buttons[label] = (btn, BG_BTN, ACCENT_BLUE)

        tk.Label(tb, bg=BG_TOPBAR).pack(side="left", fill="x", expand=True)

        right_btns = [
            ("Ngày tạo ▾",         BG_BTN, TEXT_SEC, "date"),
            ("Hiển thị: Tất cả ▾", BG_BTN, TEXT_SEC, "filter"),
        ]
        for label, bg, fg, action in right_btns:
            cmd = self._on_date_click if action == "date" else self._on_filter_click
            btn = tk.Button(
                tb, text=label, bg=bg, fg=fg,
                activebackground=bg, activeforeground=fg,
                relief="flat", bd=0, padx=12, pady=6,
                font=("Helvetica", 9, "normal"),
                cursor="hand2",
                command=cmd
            )
            btn.pack(side="left", padx=3)

    def _on_btn_click(self, view_name, current_label):
        for label, (btn, default_bg, active_bg) in self.all_buttons.items():
            if label == current_label:
                btn.configure(bg=active_bg, font=("Helvetica", 9, "bold"))
            else:
                btn.configure(bg=default_bg, font=("Helvetica", 9, "normal"))
        self.show_frame(view_name)

    def _on_date_click(self):
        print("Đã click: Lọc theo Ngày tạo")

    def _on_filter_click(self):
        print("Đã click: Bộ lọc Hiển thị")


if __name__ == "__main__":
    app = App()
    app.mainloop()