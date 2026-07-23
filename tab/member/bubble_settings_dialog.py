"""
BubbleSettingsDialog — cửa sổ popup mở ra khi bấm "⚙️ Cài đặt" trong menu
chuột trái của 1 bong bóng. Cho phép: đổi tên, đổi vai trò, chọn model LLM,
chỉnh temperature và system prompt cho riêng bong bóng đó.

Tách riêng khỏi bubble_node.py (nơi chỉ lo vẽ/kéo thả) và add_member_dialog.py
(dùng để THÊM mới) để mỗi file giữ đúng 1 trách nhiệm.
"""
import tkinter as tk
from tkinter import ttk, messagebox

from tab.member import theme

# Vài lựa chọn model phổ biến để gợi ý trong Combobox — người dùng vẫn có
# thể tự gõ tên model khác (state="normal", không ép chọn từ danh sách).
SUGGESTED_MODELS = [
    "gpt-4o-mini", "gpt-4o", "gpt-4-turbo",
    "claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022",
    "gemini-1.5-pro", "gemini-1.5-flash",
]


class BubbleSettingsDialog(tk.Toplevel):
    def __init__(self, parent, node_manager, node, on_updated=None):
        super().__init__(parent)
        self.node_manager = node_manager
        self.node = node
        self.on_updated = on_updated

        self.title(f"Cài đặt — {node.name}")
        self.configure(bg=theme.PANEL_BG)
        self.geometry("380x460")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._build_form()
        self.update_idletasks()
        self._center_on_parent(parent)

    def _center_on_parent(self, parent):
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w, h = 380, 460
        self.geometry(f"{w}x{h}+{px + (pw - w)//2}+{py + (ph - h)//2}")

    def _build_form(self):
        pad = {"padx": 16, "pady": 6}
        node = self.node

        tk.Label(self, text="⚙️ Cài đặt nhân sự", bg=theme.PANEL_BG,
                  fg=theme.TEXT_PRI, font=("Helvetica", 12, "bold")).pack(
            anchor="w", **pad)

        # Tên
        tk.Label(self, text="Tên hiển thị:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        self.name_var = tk.StringVar(value=node.name)
        tk.Entry(self, textvariable=self.name_var, bg="#1b1c26",
                  fg=theme.TEXT_PRI, insertbackground=theme.TEXT_PRI,
                  relief="flat").pack(fill="x", padx=16, pady=(0, 8))

        # Vai trò
        tk.Label(self, text="Vai trò:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        self.role_var = tk.StringVar(value=node.role)
        role_frame = tk.Frame(self, bg=theme.PANEL_BG)
        role_frame.pack(fill="x", padx=16, pady=(0, 8))
        for role in theme.ROLE_ORDER:
            tk.Radiobutton(
                role_frame, text=theme.ROLE_LABELS[role], value=role,
                variable=self.role_var, bg=theme.PANEL_BG, fg=theme.TEXT_PRI,
                selectcolor="#1b1c26", activebackground=theme.PANEL_BG,
                activeforeground=theme.TEXT_PRI,
            ).pack(side="left", padx=(0, 8))

        # Model LLM
        tk.Label(self, text="Model LLM:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        self.llm_var = tk.StringVar(value=node.llm_model)
        ttk.Combobox(self, textvariable=self.llm_var, values=SUGGESTED_MODELS,
                     state="normal").pack(fill="x", padx=16, pady=(0, 8))

        # Temperature
        tk.Label(self, text=f"Temperature:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        temp_frame = tk.Frame(self, bg=theme.PANEL_BG)
        temp_frame.pack(fill="x", padx=16, pady=(0, 8))
        self.temp_var = tk.DoubleVar(value=node.temperature)
        self.temp_value_lbl = tk.Label(
            temp_frame, text=f"{node.temperature:.2f}", bg=theme.PANEL_BG,
            fg=theme.TEXT_PRI, width=5,
        )
        tk.Scale(
            temp_frame, from_=0.0, to=1.0, resolution=0.05, orient="horizontal",
            variable=self.temp_var, bg=theme.PANEL_BG, fg=theme.TEXT_PRI,
            troughcolor="#1b1c26", highlightthickness=0, showvalue=False,
            command=lambda v: self.temp_value_lbl.config(text=f"{float(v):.2f}"),
        ).pack(side="left", fill="x", expand=True)
        self.temp_value_lbl.pack(side="left", padx=(8, 0))

        # System prompt
        tk.Label(self, text="System Prompt:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        self.prompt_text = tk.Text(
            self, height=6, bg="#1b1c26", fg=theme.TEXT_PRI,
            insertbackground=theme.TEXT_PRI, relief="flat", wrap="word",
        )
        self.prompt_text.insert("1.0", node.system_prompt)
        self.prompt_text.pack(fill="both", expand=True, padx=16, pady=(0, 8))

        # Nút hành động
        btn_frame = tk.Frame(self, bg=theme.PANEL_BG)
        btn_frame.pack(fill="x", padx=16, pady=(0, 14))

        tk.Button(
            btn_frame, text="Hủy", command=self.destroy,
            bg=theme.BG_BTN, fg=theme.TEXT_PRI, relief="flat", padx=12, pady=6,
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            btn_frame, text="✓ Lưu thay đổi", command=self._on_confirm,
            bg=theme.ACCENT_BLUE, fg=theme.TEXT_PRI, relief="flat", padx=12, pady=6,
        ).pack(side="right")

    def _on_confirm(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập tên hiển thị.",
                                    parent=self)
            return

        node = self.node
        node.rename(name)
        node.change_role(self.role_var.get())
        node.set_llm_model(self.llm_var.get().strip() or node.llm_model)
        node.set_temperature(round(float(self.temp_var.get()), 2))
        node.set_system_prompt(self.prompt_text.get("1.0", "end-1c"))

        self.node_manager.redraw_all_connections()
        canvas = self.node_manager.canvas
        if hasattr(canvas, "on_selection_changed"):
            canvas.on_selection_changed(node)

        if self.on_updated:
            self.on_updated(node)
        self.destroy()