# tab/dashboard_view.py
# ============================================================
#  DASHBOARD VIEW — PHIÊN BẢN CHUYÊN NGHIỆP
#
#  Workflow 3 giai đoạn:
#  GIAI ĐOẠN 1: Nhập goal → Lập kế hoạch
#  GIAI ĐOẠN 2: Review kế hoạch, chỉnh sửa task, setup agent
#  GIAI ĐOẠN 3: Xác nhận → Chạy
# ============================================================

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import random
import threading
import base64
import os

from tab.config import (
    BG_DARK, BG_TOPBAR, ACCENT_BLUE, ACCENT_GRN,
    TEXT_PRI, TEXT_SEC, BG_BTN
)

ACCENT_ORANGE = "#e67e22"
ACCENT_RED    = "#e74c3c"
ACCENT_PURPLE = "#8e44ad"
ACCENT_YELLOW = "#f1c40f"
ROW_ODD       = "#171a27"
ROW_EVEN      = "#1e2130"
BG_CARD       = "#1a1d2e"

ROLE_COLORS = {
    "Researcher": "#4a90e2",
    "Coder":      "#27ae60",
    "Tester":     "#8e44ad",
    "Analyst":    "#e67e22",
    "Manager":    "#c0392b",
}
AVAILABLE_ROLES = ["Researcher", "Coder", "Tester", "Analyst",
                   "Manager", "Designer", "Writer"]

# Engines có sẵn
AVAILABLE_ENGINES = ["CrewAI", "AutoGen", "Claude Agent", "Gemini Agent"]

# Cầu nối JSON sang tab Member — xem tab/team_bridge.py. Import kiểu này
# (không raise nếu thiếu) để dashboard_view.py vẫn chạy được ngay cả khi
# ai đó chưa thêm team_bridge.py vào project (chỉ mất tính năng gửi sang
# Member, không crash toàn bộ Dashboard).
try:
    from tab.team_bridge import save_plan_as_chart, TEAM_CHART_FILE
    TEAM_BRIDGE_OK = True
except ImportError:
    TEAM_BRIDGE_OK = False

try:
    from PIL import Image, ImageTk
    PILLOW_OK = True
except ImportError:
    PILLOW_OK = False


# ============================================================
#  AGENT ROW — giữ nguyên từ bản cũ
# ============================================================
class AgentRow(tk.Frame):
    def __init__(self, parent, agent_id, name, role, status,
                 on_role_change, on_delete, **kwargs):
        super().__init__(parent, bg=ROW_ODD, **kwargs)
        self.agent_id       = agent_id
        self.name           = name
        self.role           = role
        self.status         = status
        self.on_role_change = on_role_change
        self.on_delete      = on_delete
        self._build()

    def _build(self):
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=ROW_ODD)
        tk.Label(self, text=self.agent_id, fg=TEXT_SEC, bg=ROW_ODD,
                 font=("Consolas", 9), width=8, anchor="center").pack(side="left", padx=(8,0))
        tk.Label(self, text=self.name, fg=TEXT_PRI, bg=ROW_ODD,
                 font=("Helvetica", 9), width=16, anchor="w").pack(side="left", padx=4)
        role_color = ROLE_COLORS.get(self.role, ACCENT_BLUE)
        tk.Label(self, text=f" {self.role} ", fg="white", bg=role_color,
                 font=("Helvetica", 8, "bold"), padx=6, pady=2).pack(side="left", padx=4)
        tk.Button(self, text="✏️", bg=BG_BTN, fg=TEXT_SEC,
                  activebackground=ACCENT_BLUE, activeforeground=TEXT_PRI,
                  relief="flat", bd=0, padx=4, cursor="hand2",
                  command=self._open_role_editor).pack(side="left", padx=(0,6))
        self.status_label = tk.Label(self, text=self.status, fg=ACCENT_GRN,
                                     bg=ROW_ODD, font=("Helvetica", 9),
                                     width=20, anchor="center")
        self.status_label.pack(side="left", padx=4)
        tk.Button(self, text="✕", bg=ROW_ODD, fg="#555",
                  activebackground=ACCENT_RED, activeforeground=TEXT_PRI,
                  relief="flat", bd=0, padx=4, cursor="hand2",
                  command=lambda: self.on_delete(self.agent_id)).pack(side="right", padx=6)

    def _open_role_editor(self):
        popup = tk.Toplevel(self)
        popup.title(f"Đổi vai trò — {self.name}")
        popup.geometry("320x160")
        popup.resizable(False, False)
        popup.configure(bg=BG_TOPBAR)
        popup.grab_set()
        tk.Label(popup, text=f"Agent: {self.name}", fg=TEXT_PRI,
                 bg=BG_TOPBAR, font=("Helvetica", 10, "bold")).pack(pady=(14,4))
        var = tk.StringVar(value=self.role)
        combo = ttk.Combobox(popup, textvariable=var, values=AVAILABLE_ROLES,
                             font=("Helvetica", 10), width=22, state="readonly")
        combo.pack(pady=8)
        combo.focus_set()
        def _apply():
            new_role = var.get().strip()
            if not new_role: return
            self.role = new_role
            self._build()
            self.on_role_change(self.agent_id, new_role)
            popup.destroy()
        btn_f = tk.Frame(popup, bg=BG_TOPBAR)
        btn_f.pack()
        tk.Button(btn_f, text="Hủy", bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=12, pady=6,
                  cursor="hand2", command=popup.destroy).pack(side="left", padx=6)
        tk.Button(btn_f, text="Xác nhận", bg=ACCENT_BLUE, fg=TEXT_PRI,
                  relief="flat", bd=0, padx=12, pady=6,
                  cursor="hand2", command=_apply).pack(side="left")
        popup.bind("<Return>", lambda e: _apply())

    def update_status(self, status: str):
        self.status = status
        color = ACCENT_GRN
        if any(k in status.lower() for k in ["xử lý","đang","chạy"]):
            color = ACCENT_ORANGE
        if any(k in status.lower() for k in ["lỗi","dừng"]):
            color = ACCENT_RED
        if hasattr(self, "status_label"):
            self.status_label.configure(text=status, fg=color)


# ============================================================
#  PLAN TASK ROW — hàng trong bảng kế hoạch có thể chỉnh sửa
# ============================================================
class PlanTaskRow(tk.Frame):
    """Mỗi task trong kế hoạch — có thể chỉnh sửa role, mô tả, filename"""

    def __init__(self, parent, task_data: dict, on_change, on_delete, **kwargs):
        super().__init__(parent, bg=BG_CARD, **kwargs)
        self.task_data = task_data.copy()
        self.on_change = on_change
        self.on_delete = on_delete
        self._build()

    def _build(self):
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=BG_CARD, pady=4)

        tid  = self.task_data.get("task_id", "?")
        role = self.task_data.get("target_role", "")
        desc = self.task_data.get("description", "")
        fname = self.task_data.get("filename", "")

        # Header row
        hdr = tk.Frame(self, bg=BG_CARD)
        hdr.pack(fill="x", padx=8, pady=(4,2))

        # Step badge
        tk.Label(hdr, text=f" {tid} ", fg="white", bg=ACCENT_BLUE,
                 font=("Helvetica", 8, "bold"), padx=6, pady=1).pack(side="left")

        # Role pill
        role_color = ROLE_COLORS.get(role, ACCENT_BLUE)
        self.role_lbl = tk.Label(hdr, text=f" {role} ", fg="white", bg=role_color,
                                  font=("Helvetica", 8, "bold"), padx=8, pady=1)
        self.role_lbl.pack(side="left", padx=6)

        # Filename badge nếu có
        if fname:
            tk.Label(hdr, text=f"📄 {fname}", fg=ACCENT_YELLOW, bg=BG_CARD,
                     font=("Consolas", 8)).pack(side="left", padx=4)

        # Nút chỉnh sửa + xóa
        tk.Button(hdr, text="✕", bg=BG_CARD, fg="#555",
                  activebackground=ACCENT_RED, activeforeground="white",
                  relief="flat", bd=0, cursor="hand2",
                  command=lambda: self.on_delete(self.task_data)).pack(side="right")
        tk.Button(hdr, text="✏️ Sửa", bg=BG_BTN, fg=TEXT_SEC,
                  activebackground=ACCENT_BLUE, activeforeground=TEXT_PRI,
                  relief="flat", bd=0, padx=6, cursor="hand2",
                  font=("Helvetica", 8),
                  command=self._open_edit_popup).pack(side="right", padx=4)

        # Mô tả task
        desc_short = desc[:120] + "..." if len(desc) > 120 else desc
        tk.Label(self, text=desc_short, fg=TEXT_SEC, bg=BG_CARD,
                 font=("Helvetica", 9), wraplength=380, justify="left",
                 anchor="w").pack(fill="x", padx=8, pady=(0,4))

        # Separator
        tk.Frame(self, bg="#252840", height=1).pack(fill="x")

    def _open_edit_popup(self):
        popup = tk.Toplevel(self)
        popup.title(f"Chỉnh sửa Task {self.task_data.get('task_id')}")
        popup.geometry("500x320")
        popup.resizable(False, False)
        popup.configure(bg=BG_TOPBAR)
        popup.grab_set()

        tk.Label(popup, text="✏️  CHỈNH SỬA TASK",
                 fg=ACCENT_BLUE, bg=BG_TOPBAR,
                 font=("Helvetica", 11, "bold")).pack(pady=(14,10))

        form = tk.Frame(popup, bg=BG_TOPBAR, padx=20)
        form.pack(fill="x")

        # Role
        tk.Label(form, text="Vai trò (Role):", fg=TEXT_SEC, bg=BG_TOPBAR,
                 font=("Helvetica", 9)).grid(row=0, column=0, sticky="w", pady=4)
        role_var = tk.StringVar(value=self.task_data.get("target_role",""))
        ttk.Combobox(form, textvariable=role_var, values=AVAILABLE_ROLES,
                     width=20, state="readonly").grid(row=0, column=1, sticky="w", padx=8)

        # Filename
        tk.Label(form, text="Tên file:", fg=TEXT_SEC, bg=BG_TOPBAR,
                 font=("Helvetica", 9)).grid(row=1, column=0, sticky="w", pady=4)
        fname_var = tk.StringVar(value=self.task_data.get("filename",""))
        tk.Entry(form, textvariable=fname_var, bg=BG_DARK, fg=TEXT_PRI,
                 insertbackground=TEXT_PRI, width=24,
                 font=("Consolas", 9)).grid(row=1, column=1, sticky="w", padx=8)

        # Description
        tk.Label(form, text="Mô tả:", fg=TEXT_SEC, bg=BG_TOPBAR,
                 font=("Helvetica", 9)).grid(row=2, column=0, sticky="nw", pady=4)
        desc_text = tk.Text(form, bg=BG_DARK, fg=TEXT_PRI,
                            insertbackground=TEXT_PRI, width=36, height=6,
                            font=("Helvetica", 9), wrap="word")
        desc_text.grid(row=2, column=1, padx=8)
        desc_text.insert("1.0", self.task_data.get("description",""))

        def _save():
            self.task_data["target_role"]  = role_var.get().strip()
            self.task_data["filename"]     = fname_var.get().strip()
            self.task_data["description"]  = desc_text.get("1.0","end-1c").strip()
            self._build()
            self.on_change(self.task_data)
            popup.destroy()

        btn_f = tk.Frame(popup, bg=BG_TOPBAR)
        btn_f.pack(pady=12)
        tk.Button(btn_f, text="Hủy", bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=14, pady=6,
                  cursor="hand2", command=popup.destroy).pack(side="left", padx=6)
        tk.Button(btn_f, text="✅ Lưu thay đổi", bg=ACCENT_GRN, fg=TEXT_PRI,
                  relief="flat", bd=0, padx=14, pady=6,
                  cursor="hand2", command=_save).pack(side="left")


# ============================================================
#  MODULE CHECKER — kiểm tra engine/thư viện đã cài chưa
# ============================================================
class ModuleCheckerPanel(tk.Frame):
    """Bảng kiểm tra modules trước khi chạy"""

    MODULES = [
        ("CrewAI",        "crewai",          "Multi-agent framework"),
        ("Gemini API",    "google.genai",     "LLM Provider"),
        ("Groq",          "groq",             "Fast LLM Provider (optional)"),
        ("Pillow",        "PIL",              "Image attachment support"),
        ("python-dotenv", "dotenv",           "Load .env API keys"),
    ]

    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg=BG_DARK, **kwargs)
        self._build()

    def _build(self):
        tk.Label(self, text="🔍  KIỂM TRA MODULE & ENGINE",
                 fg=ACCENT_BLUE, bg=BG_DARK,
                 font=("Helvetica", 10, "bold")).pack(anchor="w", pady=(0,8))

        for name, import_str, desc in self.MODULES:
            row = tk.Frame(self, bg=BG_CARD, pady=6, padx=10)
            row.pack(fill="x", pady=2)

            # Kiểm tra import
            try:
                __import__(import_str)
                ok = True
            except ImportError:
                ok = False

            icon  = "✅" if ok else "❌"
            color = ACCENT_GRN if ok else ACCENT_RED

            tk.Label(row, text=icon, fg=color, bg=BG_CARD,
                     font=("Helvetica", 11)).pack(side="left")
            tk.Label(row, text=name, fg=TEXT_PRI, bg=BG_CARD,
                     font=("Helvetica", 9, "bold"), width=14,
                     anchor="w").pack(side="left", padx=6)
            tk.Label(row, text=desc, fg=TEXT_SEC, bg=BG_CARD,
                     font=("Helvetica", 9)).pack(side="left")

            if not ok:
                pkg = import_str.split(".")[0]
                tk.Label(row, text=f"pip install {pkg}",
                         fg=ACCENT_YELLOW, bg=BG_CARD,
                         font=("Consolas", 8)).pack(side="right", padx=6)

    def all_ok(self) -> bool:
        """Kiểm tra module bắt buộc đã cài chưa"""
        required = ["crewai", "google.genai"]
        for mod in required:
            try:
                __import__(mod)
            except ImportError:
                return False
        return True


# ============================================================
#  DASHBOARD VIEW — WORKFLOW 3 GIAI ĐOẠN
# ============================================================
class DashboardView(tk.Frame):

    # Giai đoạn workflow
    STAGE_INPUT   = "input"    # Nhập goal
    STAGE_REVIEW  = "review"   # Review kế hoạch + setup agent
    STAGE_RUNNING = "running"  # Đang chạy

    def __init__(self, parent, controller=None):
        super().__init__(parent, bg=BG_DARK)
        self.controller   = controller
        self.orchestrator = None
        self._agent_rows: dict = {}
        self.is_running   = False
        self._attached_images: list = []
        self._current_plan: list = []
        self._stage = self.STAGE_INPUT

        self._build_ui()

    # ----------------------------------------------------------
    # BUILD UI
    # ----------------------------------------------------------
    def _build_ui(self):
        # Tiêu đề + stage indicator
        top = tk.Frame(self, bg=BG_DARK)
        top.pack(fill="x", padx=20, pady=(14,0))

        tk.Label(top, text="📊  TRUNG TÂM ĐIỀU HÀNH MULTI-AGENT SYSTEM",
                 fg=TEXT_PRI, bg=BG_DARK,
                 font=("Helvetica", 13, "bold")).pack(side="left")

        # Stage indicator
        self.stage_frame = tk.Frame(top, bg=BG_DARK)
        self.stage_frame.pack(side="right")
        self._build_stage_indicator()

        # Main layout
        main = tk.Frame(self, bg=BG_DARK)
        main.pack(fill="both", expand=True, padx=20, pady=(8,16))

        self._build_left_col(main)
        self._build_right_col(main)

    def _build_stage_indicator(self):
        for w in self.stage_frame.winfo_children():
            w.destroy()

        stages = [
            (self.STAGE_INPUT,   "1. Nhập Goal"),
            (self.STAGE_REVIEW,  "2. Review & Setup"),
            (self.STAGE_RUNNING, "3. Đang Chạy"),
        ]
        for stage_id, label in stages:
            is_active = (stage_id == self._stage)
            bg    = ACCENT_BLUE if is_active else BG_BTN
            fg    = TEXT_PRI   if is_active else TEXT_SEC
            font  = ("Helvetica", 8, "bold") if is_active else ("Helvetica", 8)
            tk.Label(self.stage_frame, text=label, fg=fg, bg=bg,
                     font=font, padx=10, pady=4).pack(side="left", padx=2)

    # ── CỘT TRÁI ─────────────────────────────────────────────
    def _build_left_col(self, parent):
        self._left = tk.Frame(parent, bg=BG_TOPBAR, width=400, padx=14, pady=14)
        self._left.pack(side="left", fill="y", padx=(0,10))
        self._left.pack_propagate(False)

        # == PANEL 1: INPUT GOAL ==
        self._input_panel = tk.Frame(self._left, bg=BG_TOPBAR)
        self._input_panel.pack(fill="x")
        self._build_input_panel()

        # == PANEL 2: PLAN REVIEW (ẩn ban đầu) ==
        self._review_panel = tk.Frame(self._left, bg=BG_TOPBAR)
        self._build_review_panel()

        # == PANEL 3: AGENT SETUP (ẩn ban đầu) ==
        self._setup_panel = tk.Frame(self._left, bg=BG_TOPBAR)
        self._build_setup_panel()

        self._show_stage_panels()

    def _build_input_panel(self):
        tk.Label(self._input_panel,
                 text="🧠  NHẬP MỤC TIÊU",
                 fg=ACCENT_BLUE, bg=BG_TOPBAR,
                 font=("Helvetica", 10, "bold")).pack(anchor="w")
        tk.Label(self._input_panel,
                 text="Mô tả dự án bạn muốn AI xây dựng:",
                 fg=TEXT_SEC, bg=BG_TOPBAR,
                 font=("Helvetica", 9)).pack(anchor="w", pady=(4,2))

        self.goal_input = tk.Text(
            self._input_panel, bg=BG_DARK, fg=TEXT_PRI,
            insertbackground=TEXT_PRI, bd=0,
            font=("Helvetica", 10), height=5, wrap="word")
        self.goal_input.pack(fill="x", pady=(0,4))
        self.goal_input.insert("1.0",
            "Viết một ứng dụng máy tính đơn giản có thể cộng trừ nhân chia.")

        # Đính kèm ảnh
        attach_bar = tk.Frame(self._input_panel, bg=BG_TOPBAR)
        attach_bar.pack(fill="x", pady=(0,4))
        tk.Button(attach_bar, text="🖼️ Đính kèm ảnh",
                  bg=BG_BTN, fg=TEXT_SEC,
                  activebackground=ACCENT_PURPLE, activeforeground=TEXT_PRI,
                  relief="flat", bd=0, padx=10, pady=4,
                  font=("Helvetica", 9), cursor="hand2",
                  command=self._on_attach_image).pack(side="left")
        self.img_count_label = tk.Label(attach_bar, text="",
                                        fg=ACCENT_PURPLE, bg=BG_TOPBAR,
                                        font=("Helvetica", 9))
        self.img_count_label.pack(side="left", padx=8)
        tk.Button(attach_bar, text="✕ Xóa", bg=BG_BTN, fg="#666",
                  relief="flat", bd=0, padx=6, pady=4,
                  font=("Helvetica", 9), cursor="hand2",
                  command=self._clear_images).pack(side="right")

        self.img_preview_frame = tk.Frame(self._input_panel, bg=BG_TOPBAR)
        self.img_preview_frame.pack(fill="x", pady=(0,4))

        # Nút LẬP KẾ HOẠCH
        self.plan_btn = tk.Button(
            self._input_panel,
            text="📋  LẬP KẾ HOẠCH",
            bg=ACCENT_BLUE, fg=TEXT_PRI,
            activebackground="#2980b9", activeforeground=TEXT_PRI,
            relief="flat", bd=0, pady=10,
            font=("Helvetica", 10, "bold"), cursor="hand2",
            command=self._on_plan_clicked)
        self.plan_btn.pack(fill="x", pady=(4,0))

    def _build_review_panel(self):
        """Panel review kế hoạch + chỉnh sửa"""
        # Header
        hdr = tk.Frame(self._review_panel, bg=BG_TOPBAR)
        hdr.pack(fill="x", pady=(10,6))
        tk.Label(hdr, text="📋  KẾ HOẠCH DỰ ÁN",
                 fg=ACCENT_BLUE, bg=BG_TOPBAR,
                 font=("Helvetica", 10, "bold")).pack(side="left")
        tk.Button(hdr, text="✏️ Sửa goal",
                  bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=8, pady=3,
                  font=("Helvetica", 8), cursor="hand2",
                  command=self._go_back_to_input).pack(side="right")

        tk.Label(self._review_panel,
                 text="Xem và chỉnh sửa từng task trước khi chạy:",
                 fg=TEXT_SEC, bg=BG_TOPBAR,
                 font=("Helvetica", 9)).pack(anchor="w", pady=(0,4))

        # Scrollable task list
        canvas_frame = tk.Frame(self._review_panel, bg=BG_TOPBAR, height=220)
        canvas_frame.pack(fill="x")
        canvas_frame.pack_propagate(False)

        self._plan_canvas = tk.Canvas(canvas_frame, bg=BG_DARK,
                                      bd=0, highlightthickness=0)
        sb = tk.Scrollbar(canvas_frame, orient="vertical",
                          command=self._plan_canvas.yview)
        self._plan_canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._plan_canvas.pack(side="left", fill="both", expand=True)

        self._plan_tasks_frame = tk.Frame(self._plan_canvas, bg=BG_DARK)
        self._plan_win = self._plan_canvas.create_window(
            (0,0), window=self._plan_tasks_frame, anchor="nw")
        self._plan_tasks_frame.bind("<Configure>",
            lambda e: self._plan_canvas.configure(
                scrollregion=self._plan_canvas.bbox("all")))
        self._plan_canvas.bind("<Configure>",
            lambda e: self._plan_canvas.itemconfig(self._plan_win, width=e.width))

        # Nút thêm task
        add_bar = tk.Frame(self._review_panel, bg=BG_TOPBAR)
        add_bar.pack(fill="x", pady=(4,0))
        tk.Button(add_bar, text="➕ Thêm task",
                  bg=BG_BTN, fg=ACCENT_GRN,
                  relief="flat", bd=0, padx=8, pady=4,
                  font=("Helvetica", 8, "bold"), cursor="hand2",
                  command=self._add_blank_task).pack(side="left")
        self.plan_count_lbl = tk.Label(add_bar, text="0 tasks",
                                       fg=TEXT_SEC, bg=BG_TOPBAR,
                                       font=("Helvetica", 8))
        self.plan_count_lbl.pack(side="right")

    def _build_setup_panel(self):
        """Panel setup agent + engine trước khi chạy"""
        sep = tk.Frame(self._setup_panel, bg="#2a2d45", height=1)
        sep.pack(fill="x", pady=(12,8))

        # Engine selector
        engine_row = tk.Frame(self._setup_panel, bg=BG_TOPBAR)
        engine_row.pack(fill="x", pady=(0,8))
        tk.Label(engine_row, text="⚙️  Engine:",
                 fg=TEXT_SEC, bg=BG_TOPBAR,
                 font=("Helvetica", 9)).pack(side="left")
        self.engine_var = tk.StringVar(value="CrewAI")
        engine_combo = ttk.Combobox(engine_row, textvariable=self.engine_var,
                                    values=AVAILABLE_ENGINES,
                                    font=("Helvetica", 9), width=16,
                                    state="readonly")
        engine_combo.pack(side="left", padx=8)
        engine_combo.bind("<<ComboboxSelected>>", self._on_engine_changed)

        self.engine_status = tk.Label(engine_row, text="✅ Sẵn sàng",
                                      fg=ACCENT_GRN, bg=BG_TOPBAR,
                                      font=("Helvetica", 8))
        self.engine_status.pack(side="left")

        # Module checker toggle
        tk.Button(self._setup_panel,
                  text="🔍 Kiểm tra modules đã cài",
                  bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=8, pady=4,
                  font=("Helvetica", 8), cursor="hand2",
                  command=self._toggle_module_checker).pack(anchor="w", pady=(0,4))

        self._module_checker_frame = tk.Frame(self._setup_panel, bg=BG_DARK)
        # Ẩn ban đầu

        # Nút GỬI SANG MEMBER — ghi plan hiện tại (đã review/sửa) ra JSON để
        # tab Member đọc lại bằng nút "📥 Nạp kế hoạch từ Dashboard".
        send_row = tk.Frame(self._setup_panel, bg=BG_TOPBAR)
        send_row.pack(fill="x", pady=(4, 0))
        self.send_member_btn = tk.Button(
            send_row,
            text="📤  Gửi đội ngũ sang Member",
            bg=ACCENT_PURPLE, fg=TEXT_PRI,
            activebackground="#6c3483", activeforeground=TEXT_PRI,
            relief="flat", bd=0, pady=8,
            font=("Helvetica", 9, "bold"), cursor="hand2",
            command=self._on_send_to_member_clicked,
            state=("normal" if TEAM_BRIDGE_OK else "disabled"))
        self.send_member_btn.pack(fill="x")
        if not TEAM_BRIDGE_OK:
            tk.Label(send_row, text="⚠️ Thiếu tab/team_bridge.py",
                     fg=ACCENT_RED, bg=BG_TOPBAR,
                     font=("Helvetica", 8)).pack(anchor="w", pady=(2, 0))

        # Nút RUN
        run_row = tk.Frame(self._setup_panel, bg=BG_TOPBAR)
        run_row.pack(fill="x", pady=(8,0))

        self.run_btn = tk.Button(
            run_row,
            text="🚀  XÁC NHẬN & CHẠY",
            bg=ACCENT_GRN, fg=TEXT_PRI,
            activebackground="#1e8449", activeforeground=TEXT_PRI,
            relief="flat", bd=0, pady=12,
            font=("Helvetica", 11, "bold"), cursor="hand2",
            command=self._on_run_clicked,
            state="disabled")  # Disabled cho đến khi có kế hoạch
        self.run_btn.pack(side="left", fill="x", expand=True, padx=(0,4))

        self.stop_btn = tk.Button(
            run_row,
            text="🛑 DỪNG",
            bg=BG_BTN, fg=TEXT_SEC,
            activebackground=ACCENT_RED, activeforeground=TEXT_PRI,
            relief="flat", bd=0, pady=12, width=8,
            font=("Helvetica", 10, "bold"), cursor="hand2",
            command=self._on_stop_clicked, state="disabled")
        self.stop_btn.pack(side="right")

    # ── CỘT PHẢI ─────────────────────────────────────────────
    def _build_right_col(self, parent):
        right = tk.Frame(parent, bg=BG_DARK)
        right.pack(side="left", fill="both", expand=True)

        # Agent Pool
        agent_sec = tk.Frame(right, bg=BG_TOPBAR, padx=10, pady=10)
        agent_sec.pack(fill="x", pady=(0,10))

        hdr = tk.Frame(agent_sec, bg=BG_TOPBAR)
        hdr.pack(fill="x", pady=(0,6))
        tk.Label(hdr, text="👥  WORKERS POOL",
                 fg=ACCENT_BLUE, bg=BG_TOPBAR,
                 font=("Helvetica", 10, "bold")).pack(side="left")
        self.agent_count_badge = tk.Label(hdr, text="1 agent",
                                          fg=ACCENT_ORANGE, bg=BG_TOPBAR,
                                          font=("Helvetica", 9, "bold"))
        self.agent_count_badge.pack(side="left", padx=8)
        tk.Button(hdr, text="➕ Thêm thủ công",
                  bg=BG_BTN, fg=ACCENT_GRN,
                  relief="flat", bd=0, padx=8,
                  font=("Helvetica", 8, "bold"), cursor="hand2",
                  command=self._on_add_agent_manual).pack(side="right")

        # Column headers
        col_hdr = tk.Frame(agent_sec, bg="#0d0e15")
        col_hdr.pack(fill="x")
        for text, w in [("Mã",8),("Tên Agent",16),("Vai trò",14),("",4),("Trạng thái",20)]:
            tk.Label(col_hdr, text=text, fg=TEXT_SEC, bg="#0d0e15",
                     font=("Helvetica", 8, "bold"), width=w,
                     anchor="w").pack(side="left", padx=(8,0), pady=3)

        # Scrollable agent list
        cf = tk.Frame(agent_sec, bg=BG_DARK, height=160)
        cf.pack(fill="x")
        cf.pack_propagate(False)
        self._agent_canvas = tk.Canvas(cf, bg=BG_DARK, bd=0, highlightthickness=0)
        sb = tk.Scrollbar(cf, orient="vertical", command=self._agent_canvas.yview)
        self._agent_canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._agent_canvas.pack(side="left", fill="both", expand=True)
        self._agent_list_frame = tk.Frame(self._agent_canvas, bg=BG_DARK)
        self._agent_canvas_win = self._agent_canvas.create_window(
            (0,0), window=self._agent_list_frame, anchor="nw")
        self._agent_list_frame.bind("<Configure>",
            lambda e: self._agent_canvas.configure(
                scrollregion=self._agent_canvas.bbox("all")))
        self._agent_canvas.bind("<Configure>",
            lambda e: self._agent_canvas.itemconfig(
                self._agent_canvas_win, width=e.width))

        self._add_agent_row_widget("M01","Manager-AI","Manager","🟢 Đang trực lệnh")

        # Log
        log_sec = tk.Frame(right, bg=BG_TOPBAR, padx=10, pady=10)
        log_sec.pack(fill="both", expand=True)
        log_hdr = tk.Frame(log_sec, bg=BG_TOPBAR)
        log_hdr.pack(fill="x", pady=(0,4))
        tk.Label(log_hdr, text="📜  NHẬT KÝ THỜI GIAN THỰC",
                 fg=ACCENT_BLUE, bg=BG_TOPBAR,
                 font=("Helvetica", 10, "bold")).pack(side="left")
        tk.Button(log_hdr, text="Xóa", bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=6, font=("Helvetica", 8),
                  cursor="hand2", command=self._clear_log).pack(side="right")
        self.log_text = tk.Text(log_sec, bg="#0a0b10", fg="#a6e22e",
                                insertbackground=TEXT_PRI, bd=0,
                                font=("Consolas", 9), state="disabled")
        self.log_text.pack(fill="both", expand=True)

    # ----------------------------------------------------------
    # STAGE MANAGEMENT
    # ----------------------------------------------------------
    def _show_stage_panels(self):
        """
        Hiện/ẩn panels theo stage hiện tại.

        ⚠️ THỨ TỰ PACK QUAN TRỌNG: _setup_panel (chứa nút "🚀 XÁC NHẬN & CHẠY")
        PHẢI được pack() TRƯỚC TIÊN với side="bottom" để nó luôn giữ được
        đúng chiều cao cần thiết, ghim cố định ở đáy cột trái. Nếu pack
        _review_panel (expand=True) trước, nó sẽ chiếm hết toàn bộ khoảng
        trống còn lại trong cột trái (vì _left có pack_propagate(False) nên
        không tự giãn cao theo nội dung) — khiến _setup_panel bị bóp xuống
        gần như 0px, làm nút CHẠY biến mất hoàn toàn dù code vẫn "có" nó.
        """
        self._input_panel.pack_forget()
        self._review_panel.pack_forget()
        self._setup_panel.pack_forget()

        if self._stage == self.STAGE_INPUT:
            self._input_panel.pack(fill="x", side="top")

        elif self._stage == self.STAGE_REVIEW:
            self._setup_panel.pack(fill="x", side="bottom")
            self._input_panel.pack(fill="x", side="top")
            self._review_panel.pack(fill="both", expand=True, side="top")

        elif self._stage == self.STAGE_RUNNING:
            self._setup_panel.pack(fill="x", side="bottom")
            self._input_panel.pack(fill="x", side="top")
            self._review_panel.pack(fill="both", expand=True, side="top")

        self._build_stage_indicator()

    def _set_stage(self, stage: str):
        self._stage = stage
        self._show_stage_panels()

    def _go_back_to_input(self):
        self._set_stage(self.STAGE_INPUT)
        self.run_btn.configure(state="disabled")
        self.safe_log("↩️ Quay lại nhập goal")

    # ----------------------------------------------------------
    # PLAN MANAGEMENT
    # ----------------------------------------------------------
    def _render_plan_tasks(self):
        """Vẽ lại danh sách PlanTaskRow"""
        for w in self._plan_tasks_frame.winfo_children():
            w.destroy()

        for task in self._current_plan:
            row = PlanTaskRow(
                self._plan_tasks_frame,
                task_data = task,
                on_change = self._on_task_changed,
                on_delete = self._on_task_deleted,
            )
            row.pack(fill="x", pady=2)

        self.plan_count_lbl.configure(
            text=f"{len(self._current_plan)} tasks")

        # Enable nút RUN nếu có ít nhất 1 task
        if self._current_plan:
            self.run_btn.configure(state="normal", bg=ACCENT_GRN)

    def _on_task_changed(self, updated_task: dict):
        """Cập nhật task trong plan khi user sửa"""
        for i, t in enumerate(self._current_plan):
            if t.get("task_id") == updated_task.get("task_id"):
                self._current_plan[i] = updated_task
                break
        self.safe_log(f"✏️ Đã sửa task {updated_task.get('task_id')}: "
                      f"{updated_task.get('target_role')} — {updated_task.get('filename','')}")

    def _on_task_deleted(self, task: dict):
        tid = task.get("task_id")
        self._current_plan = [t for t in self._current_plan
                              if t.get("task_id") != tid]
        self._render_plan_tasks()
        self.safe_log(f"🗑️ Đã xóa task {tid}")

    def _add_blank_task(self):
        new_id = max((t.get("task_id",0) for t in self._current_plan), default=0) + 1
        self._current_plan.append({
            "task_id":     new_id,
            "target_role": "Coder",
            "description": "Nhập mô tả task...",
            "filename":    f"module_{new_id}.py",
            "module_desc": "",
        })
        self._render_plan_tasks()

    # ----------------------------------------------------------
    # BUTTON HANDLERS
    # ----------------------------------------------------------
    def _on_plan_clicked(self):
        """Bước 1: Gọi Manager AI lập kế hoạch"""
        goal = self.goal_input.get("1.0","end-1c").strip()
        if not goal:
            messagebox.showwarning("Thiếu goal", "Vui lòng nhập mục tiêu!")
            return

        self.plan_btn.configure(text="⏳ Đang lập kế hoạch...",
                                state="disabled", bg="#1a3a2a")
        self.safe_log(f"📥 Goal: {goal[:80]}")

        def _thread():
            try:
                if self.orchestrator:
                    self.orchestrator.dispatch_big_goal(goal,
                        images=self.get_image_payload())
                else:
                    self._demo_plan()
            except Exception as e:
                import traceback
                err = traceback.format_exc()
                print(err)  # vẫn in console để xem full traceback
                self.safe_log(f"❌ LỖI LẬP KẾ HOẠCH: {e}")
                self.safe_log("👉 Xem console để lấy traceback đầy đủ, "
                              "gửi lại để debug tiếp.")
            finally:
                self.after(0, lambda: self.plan_btn.configure(
                    text="📋  LẬP KẾ HOẠCH", state="normal", bg=ACCENT_BLUE))

        threading.Thread(target=_thread, daemon=True).start()

    def _on_engine_changed(self, event=None):
        engine = self.engine_var.get()
        checks = {
            "CrewAI":       ("crewai",      "✅ CrewAI sẵn sàng"),
            "AutoGen":      ("autogen",     "❌ Chưa cài: pip install pyautogen"),
            "Claude Agent": ("anthropic",   "❌ Chưa cài: pip install anthropic"),
            "Gemini Agent": ("google.genai","✅ Gemini sẵn sàng"),
        }
        mod, msg = checks.get(engine, ("", ""))
        try:
            if mod: __import__(mod)
            self.engine_status.configure(text=msg, fg=ACCENT_GRN)
        except ImportError:
            self.engine_status.configure(text=msg, fg=ACCENT_RED)

    def _toggle_module_checker(self):
        if self._module_checker_frame.winfo_ismapped():
            self._module_checker_frame.pack_forget()
        else:
            for w in self._module_checker_frame.winfo_children():
                w.destroy()
            ModuleCheckerPanel(self._module_checker_frame).pack(fill="x")
            self._module_checker_frame.pack(fill="x", pady=(4,0))

    def _on_run_clicked(self):
        """Bước 3: Xác nhận và chạy"""
        if not self._current_plan:
            messagebox.showwarning("Chưa có kế hoạch",
                                   "Hãy lập kế hoạch trước!")
            return

        coders = [t for t in self._current_plan
                  if t.get("target_role") == "Coder"]
        files  = [t.get("filename","?") for t in coders]

        confirm = messagebox.askyesno(
            "Xác nhận chạy",
            f"Chạy {len(self._current_plan)} tasks?\n"
            f"Files sẽ tạo: {', '.join(files)}\n\n"
            f"Engine: {self.engine_var.get()}"
        )
        if not confirm:
            return

        self.is_running = True
        self._set_stage(self.STAGE_RUNNING)
        self.run_btn.configure(text="⏳ ĐANG CHẠY...",
                               state="disabled", bg="#1a3a2a")
        self.stop_btn.configure(state="normal", bg=ACCENT_RED, fg="white")

        self.safe_log(f"🚀 Bắt đầu chạy {len(self._current_plan)} tasks "
                      f"| Engine: {self.engine_var.get()}")

        def _run():
            try:
                if self.orchestrator:
                    # Gửi plan đã chỉnh sửa vào queue
                    self.orchestrator.run_edited_plan(self._current_plan)
                else:
                    # Chế độ demo: không có orchestrator thật, vẫn cần
                    # phản hồi cho người dùng thay vì im lặng rồi tự
                    # reset nút — dễ gây hiểu lầm là bị treo/lỗi.
                    self.safe_log("⚠️ [Demo] Chưa gắn orchestrator thật — "
                                  "mô phỏng chạy xong, không có agent nào "
                                  "thực sự được sinh ra.")
            except Exception as e:
                import traceback
                err = traceback.format_exc()
                print(err)  # vẫn in console để xem full traceback
                self.safe_log(f"❌ LỖI KHI CHẠY PLAN: {e}")
                self.safe_log("👉 Agent KHÔNG được sinh ra vì lỗi trên. "
                              "Xem console để lấy traceback đầy đủ.")
            finally:
                if self.is_running:
                    self.after(0, self._reset_run_btn)

        threading.Thread(target=_run, daemon=True).start()

    def _on_send_to_member_clicked(self):
        """
        Ghi self._current_plan (đúng bản người dùng đang thấy trong bảng
        review — kể cả những task đã sửa/thêm/xóa tay) ra JSON dùng chung
        với tab Member. Không cần orchestrator thật — đây là thao tác
        file-to-file thuần túy, hoạt động cả ở chế độ demo.
        """
        if not TEAM_BRIDGE_OK:
            messagebox.showerror("Thiếu module",
                                  "Chưa có tab/team_bridge.py trong project.")
            return
        if not self._current_plan:
            messagebox.showwarning("Chưa có kế hoạch", "Hãy lập kế hoạch trước!")
            return

        goal = self.goal_input.get("1.0", "end-1c").strip()
        try:
            path = save_plan_as_chart(self._current_plan, goal)
        except Exception as e:
            self.safe_log(f"❌ Lỗi ghi sơ đồ cho Member: {e}")
            messagebox.showerror("Lỗi", f"Không ghi được sơ đồ: {e}")
            return

        self.safe_log(f"📤 Đã gửi {len(self._current_plan)} task sang Member: {path}")
        self.safe_log("👉 Mở tab Member, bấm '📥 Nạp kế hoạch từ Dashboard' "
                      "rồi '🚀 Triển khai Đội ngũ' để chạy thật.")

    def _on_stop_clicked(self):
        self.is_running = False
        self.safe_log("🛑 Nhận lệnh dừng!")
        if self.orchestrator and hasattr(self.orchestrator, "request_stop"):
            threading.Thread(target=self.orchestrator.request_stop,
                             daemon=True).start()
        for row in self._agent_rows.values():
            self.after(0, lambda r=row: r.update_status("🛑 Đã dừng"))
        self._reset_run_btn()
        self._set_stage(self.STAGE_REVIEW)

    def _reset_run_btn(self):
        self.run_btn.configure(text="🚀  XÁC NHẬN & CHẠY",
                               state="normal", bg=ACCENT_GRN)
        self.stop_btn.configure(state="disabled", bg=BG_BTN, fg=TEXT_SEC)
        self._set_stage(self.STAGE_REVIEW)

    # ----------------------------------------------------------
    # PUBLIC API
    # ----------------------------------------------------------
    def set_orchestrator(self, orchestrator):
        self.orchestrator = orchestrator

    def safe_log(self, message: str):
        self.after(0, lambda: self.append_log(message))

    def append_log(self, message: str):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f">> {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def update_plan_table(self, task_list: list):
        """Nhận plan từ Manager AI → chuyển sang stage REVIEW"""
        self._current_plan = [t.copy() for t in task_list]
        self.after(0, self._render_plan_tasks)
        self.after(0, lambda: self._set_stage(self.STAGE_REVIEW))

        coders = [t for t in task_list if t.get("target_role")=="Coder"]
        self.safe_log(f"📋 Kế hoạch: {len(task_list)} tasks | "
                      f"{len(coders)} files sẽ tạo")
        self.safe_log("👆 Xem lại kế hoạch, chỉnh sửa nếu cần rồi bấm 🚀 CHẠY")

    def add_new_agent_to_table(self, agent_id, name, role, status):
        self.after(0, lambda: self._add_agent_row_widget(
            agent_id, name, role, status))
        self.safe_log(f"👤 [{agent_id}] {name} — {role} trực tuyến.")

    def update_agent_status(self, agent_id: str, status: str):
        self.after(0, lambda: self._agent_rows[agent_id].update_status(status)
                   if agent_id in self._agent_rows else None)

    def get_image_payload(self) -> list:
        return [{"mime_type": i["mime"], "data": i["b64"]}
                for i in self._attached_images]

    # ----------------------------------------------------------
    # IMAGE ATTACHMENT
    # ----------------------------------------------------------
    def _on_attach_image(self):
        paths = filedialog.askopenfilenames(
            title="Chọn ảnh",
            filetypes=[("Ảnh","*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                       ("Tất cả","*.*")])
        if not paths: return
        for path in paths:
            if len(self._attached_images) >= 5:
                self.safe_log("⚠️ Tối đa 5 ảnh")
                break
            self._add_image(path)
        self._refresh_image_preview()

    def _add_image(self, path: str):
        try:
            with open(path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            ext  = os.path.splitext(path)[1].lower().strip(".")
            mime = {"jpg":"image/jpeg","jpeg":"image/jpeg",
                    "png":"image/png","gif":"image/gif",
                    "webp":"image/webp"}.get(ext,"image/png")
            thumb = None
            if PILLOW_OK:
                img = Image.open(path)
                img.thumbnail((60,60), Image.LANCZOS)
                thumb = ImageTk.PhotoImage(img)
            self._attached_images.append({
                "path":path,"b64":b64,"mime":mime,
                "thumb":thumb,"name":os.path.basename(path)})
        except Exception as e:
            self.safe_log(f"❌ Lỗi ảnh: {e}")

    def _refresh_image_preview(self):
        for w in self.img_preview_frame.winfo_children():
            w.destroy()
        for idx, img_data in enumerate(self._attached_images):
            cell = tk.Frame(self.img_preview_frame, bg=BG_TOPBAR, padx=2)
            cell.pack(side="left", padx=4)
            if img_data["thumb"]:
                lbl = tk.Label(cell, image=img_data["thumb"], bg="#2a2d3e")
                lbl.image = img_data["thumb"]
                lbl.pack()
            name = img_data["name"][:10]+"…" if len(img_data["name"])>10 \
                   else img_data["name"]
            tk.Label(cell, text=name, fg=TEXT_SEC, bg=BG_TOPBAR,
                     font=("Helvetica",7)).pack()
            tk.Button(cell, text="✕", bg=BG_TOPBAR, fg="#666",
                      relief="flat", bd=0, font=("Helvetica",8),
                      cursor="hand2",
                      command=lambda i=idx: self._remove_image(i)).pack()
        n = len(self._attached_images)
        self.img_count_label.configure(text=f"{n} ảnh" if n else "")

    def _remove_image(self, idx):
        if 0 <= idx < len(self._attached_images):
            self._attached_images.pop(idx)
            self._refresh_image_preview()

    def _clear_images(self):
        self._attached_images.clear()
        self._refresh_image_preview()

    # ----------------------------------------------------------
    # AGENT MANAGEMENT
    # ----------------------------------------------------------
    def _on_add_agent_manual(self):
        popup = tk.Toplevel(self)
        popup.title("Thêm Agent mới")
        popup.geometry("300x180")
        popup.resizable(False, False)
        popup.configure(bg=BG_TOPBAR)
        popup.grab_set()
        tk.Label(popup, text="Tạo Agent thủ công", fg=TEXT_PRI,
                 bg=BG_TOPBAR, font=("Helvetica",11,"bold")).pack(pady=(14,4))
        var = tk.StringVar(value="Researcher")
        combo = ttk.Combobox(popup, textvariable=var,
                             values=AVAILABLE_ROLES,
                             font=("Helvetica",10), width=22, state="readonly")
        combo.pack(pady=8)
        combo.focus_set()
        def _create():
            role = var.get().strip()
            if not role: return
            popup.destroy()
            def bg():
                if self.orchestrator:
                    self.orchestrator.spawn_agent_on_demand(role)
                else:
                    self.after(0, lambda: self._demo_add_agent(role))
            threading.Thread(target=bg, daemon=True).start()
        btn_f = tk.Frame(popup, bg=BG_TOPBAR)
        btn_f.pack()
        tk.Button(btn_f, text="Hủy", bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=12, pady=6,
                  cursor="hand2", command=popup.destroy).pack(side="left", padx=6)
        tk.Button(btn_f, text="Tạo Agent", bg=ACCENT_BLUE, fg=TEXT_PRI,
                  relief="flat", bd=0, padx=12, pady=6,
                  cursor="hand2", command=_create).pack(side="left")
        popup.bind("<Return>", lambda e: _create())

    def _add_agent_row_widget(self, agent_id, name, role, status):
        row = AgentRow(self._agent_list_frame,
                       agent_id=agent_id, name=name,
                       role=role, status=status,
                       on_role_change=self._on_agent_role_changed,
                       on_delete=self._on_agent_deleted)
        row.pack(fill="x", pady=1)
        self._agent_rows[agent_id] = row
        self._refresh_agent_count()

    def _refresh_agent_count(self):
        n = len(self._agent_rows)
        self.agent_count_badge.configure(
            text=f"{n} agent{'s' if n>1 else ''}")

    def _on_agent_role_changed(self, agent_id, new_role):
        self.safe_log(f"✏️ Agent {agent_id} → {new_role}")
        if self.orchestrator and hasattr(self.orchestrator,"update_agent_role"):
            self.orchestrator.update_agent_role(agent_id, new_role)

    def _on_agent_deleted(self, agent_id):
        if agent_id == "M01":
            self.safe_log("⚠️ Không thể xóa Manager!")
            return
        row = self._agent_rows.pop(agent_id, None)
        if row: row.destroy()
        self._refresh_agent_count()
        self.safe_log(f"🗑️ Ngắt kết nối Agent {agent_id}")

    # ----------------------------------------------------------
    # HELPERS
    # ----------------------------------------------------------
    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0","end")
        self.log_text.configure(state="disabled")

    def _demo_plan(self):
        fake = [
            {"task_id":1,"target_role":"Researcher",
             "description":"Phân tích yêu cầu và thiết kế cấu trúc project",
             "filename":"","module_desc":"Research & Design"},
            {"task_id":2,"target_role":"Coder",
             "description":"Viết file main.py — entry point ứng dụng",
             "filename":"main.py","module_desc":"Entry point"},
            {"task_id":3,"target_role":"Coder",
             "description":"Viết file calculator.py — logic tính toán",
             "filename":"calculator.py","module_desc":"Core logic"},
        ]
        self.after(500, lambda: self.update_plan_table(fake))
        self.safe_log("🧠 [Demo] Giả lập kế hoạch...")

    def _demo_add_agent(self, role):
        aid = f"A{random.randint(10,99)}"
        self._add_agent_row_widget(aid, f"Agent-{role}-{aid}",
                                   role, "🟢 Đang đợi...")