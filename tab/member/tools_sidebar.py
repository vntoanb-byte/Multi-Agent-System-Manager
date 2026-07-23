"""
ToolsSidebar — thanh bên trái liệt kê toàn bộ 109 tool (từ tab/member/tools_data.py),
nhóm theo danh mục, có thể thu gọn/mở rộng từng nhóm, có ô tìm kiếm nhanh, và
cho phép click vào 1 tool để gán cho bong bóng đang được chọn trên canvas.
"""
import tkinter as tk

from tab.member import theme
from tab.member.tools_data import TOOLS_BY_CATEGORY, TOTAL_TOOLS


class ToolsSidebar(tk.Frame):
    def __init__(self, parent, node_manager, width=280):
        super().__init__(parent, bg=theme.SIDEBAR_BG, width=width)
        self.pack_propagate(False)
        self.node_manager = node_manager
        self._category_frames = {}
        self._expanded = {}

        self._build_header()
        self._build_search()
        self._build_scroll_area()
        self._render_categories()

    # ------------------------------------------------------------------ #
    def _build_header(self):
        header = tk.Frame(self, bg=theme.SIDEBAR_BG)
        header.pack(fill="x", padx=10, pady=(10, 4))
        tk.Label(
            header, text="🧰 CÔNG CỤ AI (109 TOOL)", bg=theme.SIDEBAR_BG,
            fg=theme.TEXT_PRI, font=("Helvetica", 11, "bold"),
        ).pack(anchor="w")
        self.hint_label = tk.Label(
            header,
            text="Chọn 1 bong bóng trên sơ đồ, sau đó bấm vào tool để gán.",
            bg=theme.SIDEBAR_BG, fg=theme.TEXT_SEC, font=("Helvetica", 8),
            wraplength=width_hint(),
            justify="left",
        )
        self.hint_label.pack(anchor="w", pady=(2, 0))

    def _build_search(self):
        search_frame = tk.Frame(self, bg=theme.SIDEBAR_BG)
        search_frame.pack(fill="x", padx=10, pady=(4, 6))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._render_categories())
        entry = tk.Entry(
            search_frame, textvariable=self.search_var, bg="#1b1c26",
            fg=theme.TEXT_PRI, insertbackground=theme.TEXT_PRI, relief="flat",
        )
        entry.insert(0, "")
        entry.pack(fill="x", ipady=4)
        entry.bind("<FocusIn>", lambda e: None)
        # placeholder giả lập
        self._placeholder = "🔍 Tìm tool..."
        entry.insert(0, self._placeholder)
        entry.config(fg=theme.TEXT_SEC)

        def on_focus_in(_):
            if entry.get() == self._placeholder:
                entry.delete(0, tk.END)
                entry.config(fg=theme.TEXT_PRI)

        def on_focus_out(_):
            if not entry.get():
                entry.insert(0, self._placeholder)
                entry.config(fg=theme.TEXT_SEC)

        entry.bind("<FocusIn>", on_focus_in)
        entry.bind("<FocusOut>", on_focus_out)
        self._search_entry = entry

    def _build_scroll_area(self):
        wrap = tk.Frame(self, bg=theme.SIDEBAR_BG)
        wrap.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(wrap, bg=theme.SIDEBAR_BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=theme.SIDEBAR_BG)

        self.inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Chỉ bắt sự kiện lăn chuột khi con trỏ đang ở TRONG sidebar — dùng
        # bind_all() vô điều kiện sẽ chặn luôn cả thao tác lăn chuột/zoom
        # trên canvas sơ đồ chính ở bên phải.
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._on_mousewheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # ------------------------------------------------------------------ #
    def _current_query(self):
        q = self.search_var.get().strip().lower()
        if q == self._placeholder.lower():
            return ""
        return q

    def _render_categories(self):
        if not hasattr(self, "inner"):
            return  # sidebar chưa dựng xong khung cuộn (gọi trace quá sớm lúc khởi tạo)
        for child in self.inner.winfo_children():
            child.destroy()

        query = self._current_query()

        for cat_title, items in TOOLS_BY_CATEGORY.items():
            filtered = [
                it for it in items
                if not query or query in it["name"].lower() or query in it["desc"].lower()
            ]
            if not filtered:
                continue

            expanded = self._expanded.get(cat_title, bool(query))

            cat_header = tk.Frame(self.inner, bg=theme.PANEL_BG, cursor="hand2")
            cat_header.pack(fill="x", pady=(4, 0))
            arrow = "▾" if expanded else "▸"
            lbl = tk.Label(
                cat_header, text=f"{arrow}  {cat_title}  ({len(filtered)})",
                bg=theme.PANEL_BG, fg=theme.TEXT_PRI, font=theme.FONT_SIDEBAR_CAT,
                anchor="w", padx=8, pady=6,
            )
            lbl.pack(fill="x")

            items_frame = tk.Frame(self.inner, bg=theme.SIDEBAR_BG)
            if expanded:
                items_frame.pack(fill="x")
                for it in filtered:
                    self._render_tool_item(items_frame, it)

            def toggle(title=cat_title):
                self._expanded[title] = not self._expanded.get(title, False)
                self._render_categories()

            cat_header.bind("<Button-1>", lambda e, t=toggle: t())
            lbl.bind("<Button-1>", lambda e, t=toggle: t())

    def _render_tool_item(self, parent, item):
        row = tk.Frame(parent, bg=theme.SIDEBAR_BG, cursor="hand2")
        row.pack(fill="x", padx=(14, 4), pady=1)

        name_lbl = tk.Label(
            row, text=f"• {item['name']}", bg=theme.SIDEBAR_BG, fg=theme.TEXT_PRI,
            font=theme.FONT_SIDEBAR_ITEM, anchor="w",
        )
        name_lbl.pack(fill="x")

        def on_click(_e=None, tool_name=item["name"]):
            self._assign_to_selected(tool_name)

        def on_enter(_e):
            row.configure(bg="#2f3244")
            name_lbl.configure(bg="#2f3244")

        def on_leave(_e):
            row.configure(bg=theme.SIDEBAR_BG)
            name_lbl.configure(bg=theme.SIDEBAR_BG)

        for widget in (row, name_lbl):
            widget.bind("<Button-1>", on_click)
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)

        self._tooltip_bind(name_lbl, item["desc"])

    def _tooltip_bind(self, widget, text):
        tip = {"win": None}

        def show(_e):
            x = widget.winfo_rootx() + 20
            y = widget.winfo_rooty() + 20
            win = tk.Toplevel(widget)
            win.wm_overrideredirect(True)
            win.wm_geometry(f"+{x}+{y}")
            tk.Label(
                win, text=text, bg="#111218", fg=theme.TEXT_PRI,
                font=("Helvetica", 8), wraplength=260, justify="left",
                padx=8, pady=6, relief="solid", bd=1,
            ).pack()
            tip["win"] = win

        def hide(_e):
            if tip["win"] is not None:
                tip["win"].destroy()
                tip["win"] = None

        widget.bind("<Enter>", show, add="+")
        widget.bind("<Leave>", hide, add="+")

    # ------------------------------------------------------------------ #
    def _assign_to_selected(self, tool_name):
        ok = self.node_manager.assign_tool_to_selected(tool_name)
        if not ok:
            self.hint_label.configure(
                text="⚠️ Hãy click chọn 1 bong bóng trước khi gán tool.",
                fg="#ffd166",
            )
            self.after(2500, self._reset_hint)

    def _reset_hint(self):
        self.hint_label.configure(
            text="Chọn 1 bong bóng trên sơ đồ, sau đó bấm vào tool để gán.",
            fg=theme.TEXT_SEC,
        )

    def on_selection_changed(self, node):
        if node is None:
            self._reset_hint()
        else:
            self.hint_label.configure(
                text=f"Đang chọn: {node.name} — click tool để gán ({len(node.tools)} đã gán).",
                fg=theme.ACCENT_GRN,
            )


def width_hint():
    return 250