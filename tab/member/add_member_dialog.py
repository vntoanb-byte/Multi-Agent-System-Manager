"""
AddMemberDialog — cửa sổ popup hiện ra khi bấm nút "+": nhập tên, chọn vai
trò (Giám đốc / Quản lý / Nhân viên) và chọn báo cáo cho ai (cha trong sơ đồ).
Tách riêng thành file này để member_view.py không bị phình to; sau này muốn
đổi UI của form thêm người thì chỉ sửa đúng 1 file.
"""
import tkinter as tk
from tkinter import ttk, messagebox

from tab.member import theme


class AddMemberDialog(tk.Toplevel):
    def __init__(self, parent, node_manager, on_added=None):
        super().__init__(parent)
        self.node_manager = node_manager
        self.on_added = on_added

        self.title("Thêm Quản lý / Nhân viên")
        self.configure(bg=theme.PANEL_BG)
        self.geometry("360x300")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._build_form()
        self.update_idletasks()
        self._center_on_parent(parent)

    def _center_on_parent(self, parent):
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w, h = 360, 300
        self.geometry(f"{w}x{h}+{px + (pw - w)//2}+{py + (ph - h)//2}")

    def _build_form(self):
        pad = {"padx": 16, "pady": 6}

        tk.Label(self, text="➕ Thêm nhân sự vào sơ đồ", bg=theme.PANEL_BG,
                  fg=theme.TEXT_PRI, font=("Helvetica", 12, "bold")).pack(
            anchor="w", **pad)

        # Tên
        tk.Label(self, text="Tên hiển thị:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        self.name_var = tk.StringVar()
        tk.Entry(self, textvariable=self.name_var, bg="#1b1c26",
                  fg=theme.TEXT_PRI, insertbackground=theme.TEXT_PRI,
                  relief="flat").pack(fill="x", padx=16, pady=(0, 8))

        # Vai trò
        tk.Label(self, text="Vai trò:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        self.role_var = tk.StringVar(value="employee")
        role_frame = tk.Frame(self, bg=theme.PANEL_BG)
        role_frame.pack(fill="x", padx=16, pady=(0, 8))
        for role in theme.ROLE_ORDER:
            tk.Radiobutton(
                role_frame, text=theme.ROLE_LABELS[role], value=role,
                variable=self.role_var, bg=theme.PANEL_BG, fg=theme.TEXT_PRI,
                selectcolor="#1b1c26", activebackground=theme.PANEL_BG,
                activeforeground=theme.TEXT_PRI,
            ).pack(side="left", padx=(0, 10))

        # Báo cáo cho ai (cha)
        tk.Label(self, text="Báo cáo cho:", bg=theme.PANEL_BG,
                  fg=theme.TEXT_SEC).pack(anchor="w", padx=16)
        self.parent_var = tk.StringVar()
        options = ["(Không có — cấp cao nhất)"] + [
            f"{name}  [{theme.ROLE_LABELS.get(role, role)}]"
            for _, name, role in self.node_manager.all_names()
        ]
        self._parent_ids = [None] + [nid for nid, _, _ in self.node_manager.all_names()]
        self.parent_var.set(options[0])
        combo = ttk.Combobox(self, textvariable=self.parent_var, values=options,
                              state="readonly")
        combo.pack(fill="x", padx=16, pady=(0, 8))
        self._parent_options = options

        # Nút hành động
        btn_frame = tk.Frame(self, bg=theme.PANEL_BG)
        btn_frame.pack(fill="x", padx=16, pady=(14, 0))

        tk.Button(
            btn_frame, text="Hủy", command=self.destroy,
            bg=theme.BG_BTN, fg=theme.TEXT_PRI, relief="flat", padx=12, pady=6,
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            btn_frame, text="✓ Thêm vào sơ đồ", command=self._on_confirm,
            bg=theme.ACCENT_BLUE, fg=theme.TEXT_PRI, relief="flat", padx=12, pady=6,
        ).pack(side="right")

    def _on_confirm(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập tên hiển thị.",
                                    parent=self)
            return

        role = self.role_var.get()
        idx = self._parent_options.index(self.parent_var.get())
        parent_id = self._parent_ids[idx]

        node = self.node_manager.add_node(name=name, role=role, parent_id=parent_id)

        if self.on_added:
            self.on_added(node)
        self.destroy()