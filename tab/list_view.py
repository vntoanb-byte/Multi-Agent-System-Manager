# tab/list_view.py
# ============================================================
#  LIST VIEW v2 — IDE-STYLE AI ACTIVITY MONITOR
#  Giữ nguyên toàn bộ code cũ + thêm:
#  1. CMD OBSERVER — terminal nhúng quan sát lệnh AI chạy
#  2. push_cmd_event() / push_cmd_result() API mới
#  3. set_orchestrator() để kết nối hệ thống
# ============================================================

import tkinter as tk
from tkinter import ttk
import difflib
import os
from datetime import datetime

from tab.config import BG_DARK, TEXT_PRI, TEXT_SEC, BG_TOPBAR

# ── Màu mở rộng ─────────────────────────────────────────────
ACCENT_BLUE   = "#4a90e2"
ACCENT_GRN    = "#27ae60"
ACCENT_ORANGE = "#e67e22"
ACCENT_RED    = "#e74c3c"
ACCENT_PURPLE = "#9b59b6"
ACCENT_CYAN   = "#1abc9c"
ACCENT_YELLOW = "#f1c40f"
BG_BTN        = "#22253a"
BG_CARD       = "#1a1d2e"
BG_PANEL      = "#141622"
BG_TREE       = "#11121b"
BG_CMD        = "#0a0c12"
BORDER_COLOR  = "#2a2d42"

DIFF_ADD_BG = "#0c2d1a"
DIFF_ADD_FG = "#5fd97f"
DIFF_DEL_BG = "#3a1414"
DIFF_DEL_FG = "#ff7b7b"
DIFF_CTX_FG = "#7d8590"
DIFF_HDR_FG = ACCENT_CYAN

FILE_ICONS = {
    ".py": "🐍", ".js": "📜", ".ts": "📘", ".json": "🗂️",
    ".md": "📝", ".txt": "📄", ".html": "🌐", ".css": "🎨",
    ".yaml": "⚙️", ".yml": "⚙️", ".env": "🔑", ".csv": "📊",
    ".png": "🖼️", ".jpg": "🖼️", ".zip": "🗜️",
}


def _file_icon(filepath: str) -> str:
    ext = os.path.splitext(filepath)[1].lower()
    return FILE_ICONS.get(ext, "📄")


def _now_str() -> str:
    return datetime.now().strftime("%H:%M:%S")


# ════════════════════════════════════════════════════════════
#  FILE TREE PANEL — giữ nguyên hoàn toàn
# ════════════════════════════════════════════════════════════

class FileTreePanel(tk.Frame):
    def __init__(self, parent, on_select=None, **kw):
        super().__init__(parent, bg=BG_TREE, **kw)
        self._on_select = on_select
        self._files: dict = {}
        self._tree_ids: dict = {}
        self._build()

    def _build(self):
        hdr = tk.Frame(self, bg=BG_TREE)
        hdr.pack(fill="x", padx=8, pady=(8, 4))
        tk.Label(hdr, text="📁 FILES ĐÃ ĐỘNG VÀO", fg=ACCENT_CYAN, bg=BG_TREE,
                 font=("Helvetica", 9, "bold")).pack(side="left")
        self._count_var = tk.StringVar(value="0")
        tk.Label(hdr, textvariable=self._count_var, fg=TEXT_SEC, bg=BG_TREE,
                 font=("Helvetica", 8)).pack(side="right")

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Files.Treeview",
                        background=BG_TREE, fieldbackground=BG_TREE,
                        foreground=TEXT_PRI, borderwidth=0,
                        rowheight=24, font=("Helvetica", 9))
        style.map("Files.Treeview",
                  background=[("selected", "#27304a")],
                  foreground=[("selected", TEXT_PRI)])
        style.layout("Files.Treeview", [('Treeview.treearea', {'sticky': 'nswe'})])

        tf = tk.Frame(self, bg=BG_TREE)
        tf.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        self._tree = ttk.Treeview(tf, style="Files.Treeview",
                                  show="tree", selectmode="browse")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._tree.pack(side="left", fill="both", expand=True)
        self._tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self._tree.tag_configure("create", foreground=ACCENT_GRN)
        self._tree.tag_configure("edit",   foreground=ACCENT_BLUE)
        self._tree.tag_configure("delete", foreground=ACCENT_RED,
                                 font=("Helvetica", 9, "overstrike"))
        self._tree.tag_configure("folder", foreground=TEXT_SEC)

    def _on_tree_select(self, event):
        sel = self._tree.selection()
        if not sel: return
        item_id = sel[0]
        for path, tid in self._tree_ids.items():
            if tid == item_id and path in self._files:
                if self._on_select: self._on_select(path)
                return

    def touch_file(self, filepath: str, action: str, agent_id: str = ""):
        filepath = filepath.replace("\\", "/")
        self._files[filepath] = {"action": action, "ts": _now_str(), "agent": agent_id}
        self._ensure_path_in_tree(filepath, action)
        self._count_var.set(str(len(self._files)))

    def clear(self):
        self._tree.delete(*self._tree.get_children())
        self._files.clear()
        self._tree_ids.clear()
        self._count_var.set("0")

    def get_file_meta(self, filepath: str) -> dict:
        return self._files.get(filepath.replace("\\", "/"), {})

    def _ensure_path_in_tree(self, filepath: str, action: str):
        parts = filepath.split("/")
        parent = ""
        accum = ""
        for i, part in enumerate(parts):
            accum = f"{accum}/{part}" if accum else part
            is_leaf = (i == len(parts) - 1)
            if accum in self._tree_ids:
                node_id = self._tree_ids[accum]
                if is_leaf:
                    icon = "🗑️" if action == "DELETE" else _file_icon(part)
                    self._tree.item(node_id, text=f"{icon}  {part}",
                                    tags=(action.lower(),))
            else:
                icon = "📁" if not is_leaf else (
                    "🗑️" if action == "DELETE" else _file_icon(part))
                tag = "folder" if not is_leaf else action.lower()
                node_id = self._tree.insert(parent, "end",
                                            text=f"{icon}  {part}",
                                            open=True, tags=(tag,))
                self._tree_ids[accum] = node_id
            parent = node_id


# ════════════════════════════════════════════════════════════
#  DIFF VIEWER PANEL — giữ nguyên hoàn toàn
# ════════════════════════════════════════════════════════════

class DiffViewerPanel(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=BG_PANEL, **kw)
        self._build()

    def _build(self):
        hdr = tk.Frame(self, bg=BG_PANEL)
        hdr.pack(fill="x", padx=10, pady=(8, 4))
        tk.Label(hdr, text="🔍 DIFF VIEWER", fg=ACCENT_CYAN, bg=BG_PANEL,
                 font=("Helvetica", 9, "bold")).pack(side="left")
        self._path_var = tk.StringVar(value="Chưa chọn file")
        tk.Label(hdr, textvariable=self._path_var, fg=TEXT_PRI, bg=BG_PANEL,
                 font=("Consolas", 9)).pack(side="left", padx=10)
        self._meta_var = tk.StringVar(value="")
        tk.Label(hdr, textvariable=self._meta_var, fg=TEXT_SEC, bg=BG_PANEL,
                 font=("Helvetica", 8)).pack(side="right")

        tk.Frame(self, bg=BORDER_COLOR, height=1).pack(fill="x", padx=6)

        legend = tk.Frame(self, bg=BG_PANEL)
        legend.pack(fill="x", padx=10, pady=(4, 0))
        tk.Label(legend, text="● Thêm", fg=DIFF_ADD_FG, bg=BG_PANEL,
                 font=("Helvetica", 8)).pack(side="left", padx=(0, 10))
        tk.Label(legend, text="● Xóa", fg=DIFF_DEL_FG, bg=BG_PANEL,
                 font=("Helvetica", 8)).pack(side="left")

        body = tk.Frame(self, bg=BG_PANEL)
        body.pack(fill="both", expand=True, padx=6, pady=6)
        self._text = tk.Text(body, bg="#0d0e15", fg=TEXT_PRI, bd=0,
                             font=("Consolas", 10), wrap="none",
                             state="disabled", insertbackground=TEXT_PRI)
        ysb = tk.Scrollbar(body, orient="vertical", command=self._text.yview)
        xsb = tk.Scrollbar(body, orient="horizontal", command=self._text.xview)
        self._text.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        ysb.pack(side="right", fill="y")
        xsb.pack(side="bottom", fill="x")
        self._text.pack(side="left", fill="both", expand=True)

        self._text.tag_configure("add", background=DIFF_ADD_BG, foreground=DIFF_ADD_FG)
        self._text.tag_configure("del", background=DIFF_DEL_BG, foreground=DIFF_DEL_FG)
        self._text.tag_configure("ctx", foreground=DIFF_CTX_FG)
        self._text.tag_configure("hdr", foreground=DIFF_HDR_FG,
                                 font=("Consolas", 10, "bold"))
        self._text.tag_configure("ln",  foreground="#4a4f6a")

    def show_diff(self, filepath, old_content, new_content, meta=None):
        self._path_var.set(filepath)
        if meta:
            agent = meta.get("agent", "")
            ts = meta.get("ts", "")
            self._meta_var.set(f"{agent}  •  {ts}" if agent else ts)

        old_lines = (old_content or "").splitlines()
        new_lines = (new_content or "").splitlines()
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")

        if not old_content and new_content:
            self._text.insert("end", "── FILE MỚI ──\n\n", "hdr")
            for i, line in enumerate(new_lines, 1):
                self._text.insert("end", f"{i:>4} │ ", "ln")
                self._text.insert("end", f"+ {line}\n", "add")
        elif old_content and not new_content:
            self._text.insert("end", "── FILE ĐÃ XÓA ──\n\n", "hdr")
            for i, line in enumerate(old_lines, 1):
                self._text.insert("end", f"{i:>4} │ ", "ln")
                self._text.insert("end", f"- {line}\n", "del")
        else:
            sm = difflib.SequenceMatcher(None, old_lines, new_lines)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal":
                    for k, line in enumerate(old_lines[i1:i2]):
                        self._text.insert("end", f"{i1+k+1:>4} │ ", "ln")
                        self._text.insert("end", f"  {line}\n", "ctx")
                elif tag == "delete":
                    for k, line in enumerate(old_lines[i1:i2]):
                        self._text.insert("end", f"{i1+k+1:>4} │ ", "ln")
                        self._text.insert("end", f"- {line}\n", "del")
                elif tag == "insert":
                    for k, line in enumerate(new_lines[j1:j2]):
                        self._text.insert("end", f"{j1+k+1:>4} │ ", "ln")
                        self._text.insert("end", f"+ {line}\n", "add")
                elif tag == "replace":
                    for k, line in enumerate(old_lines[i1:i2]):
                        self._text.insert("end", f"{i1+k+1:>4} │ ", "ln")
                        self._text.insert("end", f"- {line}\n", "del")
                    for k, line in enumerate(new_lines[j1:j2]):
                        self._text.insert("end", f"{j1+k+1:>4} │ ", "ln")
                        self._text.insert("end", f"+ {line}\n", "add")

        self._text.configure(state="disabled")

    def clear(self):
        self._path_var.set("Chưa chọn file")
        self._meta_var.set("")
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")


# ════════════════════════════════════════════════════════════
#  CMD OBSERVER PANEL ← MỚI THÊM
#  Hiện thị mọi lệnh shell AI chạy + kết quả
# ════════════════════════════════════════════════════════════

class CmdObserverPanel(tk.Frame):
    """
    Terminal nhúng quan sát lệnh CMD/bash mà AI đang thực thi.
    agent publish event CMD_RUN → bridge gọi push_cmd_event()
    agent publish event CMD_RESULT → bridge gọi push_cmd_result()
    """

    def __init__(self, parent, **kw):
        super().__init__(parent, bg=BG_CMD, **kw)
        self._cmd_count = 0
        self._error_count = 0
        self._build()

    def _build(self):
        # Header
        hdr = tk.Frame(self, bg="#060810", height=36)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        tk.Label(hdr, text="💻  CMD OBSERVER — AI TERMINAL",
                 fg=ACCENT_CYAN, bg="#060810",
                 font=("Helvetica", 9, "bold")).pack(side="left", padx=10)

        self._cmd_badge = tk.Label(hdr, text="0 lệnh",
                                   fg=ACCENT_ORANGE, bg="#060810",
                                   font=("Helvetica", 8, "bold"))
        self._cmd_badge.pack(side="left", padx=6)

        self._err_badge = tk.Label(hdr, text="0 lỗi",
                                   fg="#555", bg="#060810",
                                   font=("Helvetica", 8))
        self._err_badge.pack(side="left", padx=6)

        # Toolbar
        bar = tk.Frame(hdr, bg="#060810")
        bar.pack(side="right", padx=8)
        tk.Button(bar, text="⟳ Xóa", bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=8, pady=2,
                  font=("Helvetica", 8), cursor="hand2",
                  command=self.clear).pack(side="right", padx=4)

        self._autoscroll_var = tk.BooleanVar(value=True)
        tk.Checkbutton(bar, text="Auto-scroll",
                       variable=self._autoscroll_var,
                       fg=TEXT_SEC, bg="#060810",
                       selectcolor="#060810",
                       activebackground="#060810",
                       font=("Helvetica", 8)).pack(side="right")

        # Separator
        tk.Frame(self, bg=BORDER_COLOR, height=1).pack(fill="x")

        # Terminal text
        txt_frame = tk.Frame(self, bg=BG_CMD)
        txt_frame.pack(fill="both", expand=True)

        self._text = tk.Text(txt_frame,
                             bg=BG_CMD, fg="#c0d0c0",
                             insertbackground=ACCENT_GRN,
                             bd=0, font=("Consolas", 10),
                             state="disabled", wrap="word")
        sb = tk.Scrollbar(txt_frame, orient="vertical",
                          command=self._text.yview)
        self._text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._text.pack(side="left", fill="both", expand=True, padx=4, pady=4)

        # Tags màu
        self._text.tag_configure("prompt",  foreground=ACCENT_GRN,
                                 font=("Consolas", 10, "bold"))
        self._text.tag_configure("agent",   foreground=ACCENT_CYAN,
                                 font=("Consolas", 9, "italic"))
        self._text.tag_configure("cmd",     foreground="#e2e8f0",
                                 font=("Consolas", 10))
        self._text.tag_configure("ts",      foreground="#3d5a80",
                                 font=("Consolas", 8))
        self._text.tag_configure("out_ok",  foreground="#88b88a")
        self._text.tag_configure("out_err", foreground=DIFF_DEL_FG,
                                 font=("Consolas", 9))
        self._text.tag_configure("divider", foreground="#2a2d42")
        self._text.tag_configure("status_ok",  foreground=ACCENT_GRN,
                                 font=("Consolas", 9, "bold"))
        self._text.tag_configure("status_err", foreground=ACCENT_RED,
                                 font=("Consolas", 9, "bold"))

        # Hiển thị banner mở đầu
        self._append("┌─────────────────────────────────────────────┐\n", "divider")
        self._append("│  CMD OBSERVER — quan sát lệnh AI thực thi  │\n", "divider")
        self._append("└─────────────────────────────────────────────┘\n\n", "divider")

    # ── Public API ───────────────────────────────────────────
    def push_cmd_event(self, agent_id: str, command: str,
                       status: str = "running"):
        """Hiện thị lệnh đang chạy — gọi từ telemetry_bridge."""
        self._cmd_count += 1
        self._cmd_badge.configure(text=f"{self._cmd_count} lệnh")
        ts = _now_str()
        self._append(f"[{ts}] ", "ts")
        if agent_id:
            self._append(f"({agent_id}) ", "agent")
        self._append("$ ", "prompt")
        self._append(f"{command}\n", "cmd")

    def push_cmd_result(self, agent_id: str, output: str,
                        success: bool = True):
        """Hiện thị kết quả lệnh — gọi từ telemetry_bridge."""
        if not output:
            output = "(Không có output)"

        lines = output.split("\n")
        tag = "out_ok" if success else "out_err"
        for line in lines[:50]:  # Giới hạn 50 dòng để tránh spam
            self._append(f"  {line}\n", tag)
        if len(lines) > 50:
            self._append(f"  ... ({len(lines)-50} dòng bị ẩn)\n", "ts")

        # Status badge
        if success:
            self._append("  ✓ Thành công\n\n", "status_ok")
        else:
            self._error_count += 1
            self._err_badge.configure(
                text=f"{self._error_count} lỗi", fg=ACCENT_RED)
            self._append("  ✗ Thất bại\n\n", "status_err")

        self._append("─" * 50 + "\n", "divider")

    def push_raw(self, text: str, tag: str = "out_ok"):
        """Push text thô — dùng cho log tự do."""
        self._append(text + "\n", tag)

    def clear(self):
        self._cmd_count = 0
        self._error_count = 0
        self._cmd_badge.configure(text="0 lệnh")
        self._err_badge.configure(text="0 lỗi", fg="#555")
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")
        self._append("┌── Đã xóa log ──┐\n\n", "divider")

    # ── Internal ─────────────────────────────────────────────
    def _append(self, text: str, tag: str = ""):
        self._text.configure(state="normal")
        if tag:
            self._text.insert("end", text, tag)
        else:
            self._text.insert("end", text)
        if self._autoscroll_var.get():
            self._text.see("end")
        self._text.configure(state="disabled")


# ════════════════════════════════════════════════════════════
#  LOG CONSOLE PANEL — giữ nguyên hoàn toàn
# ════════════════════════════════════════════════════════════

class LogConsolePanel(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=BG_DARK, **kw)
        self.retry_count = 0
        self.tool_calls = 0
        self.files_created = 0
        self._build()

    def _build(self):
        stats = tk.Frame(self, bg=BG_TOPBAR, height=40)
        stats.pack(fill="x", side="top", padx=5, pady=5)
        stats.pack_propagate(False)

        self.lbl_retry = tk.Label(stats, text="🔄 Số lần sửa lỗi: 0",
                                  fg=ACCENT_YELLOW, bg=BG_TOPBAR,
                                  font=("Helvetica", 11, "bold"))
        self.lbl_retry.pack(side="left", padx=15)
        self.lbl_tools = tk.Label(stats, text="🛠️ Tool đã gọi: 0",
                                  fg=ACCENT_CYAN, bg=BG_TOPBAR,
                                  font=("Helvetica", 11, "bold"))
        self.lbl_tools.pack(side="left", padx=15)
        self.lbl_files = tk.Label(stats, text="📂 File đã tạo: 0",
                                  fg=ACCENT_BLUE, bg=BG_TOPBAR,
                                  font=("Helvetica", 11, "bold"))
        self.lbl_files.pack(side="left", padx=15)
        tk.Button(stats, text="Xóa Log", bg=ACCENT_RED, fg="white",
                  font=("Helvetica", 9), relief="flat", bd=0, padx=10,
                  cursor="hand2", command=self.clear_log).pack(
                      side="right", padx=10, pady=5)

        log_frame = tk.Frame(self, bg=BG_DARK)
        log_frame.pack(fill="both", expand=True, padx=5, pady=5)
        sb = tk.Scrollbar(log_frame)
        sb.pack(side="right", fill="y")
        self.log_text = tk.Text(log_frame, bg="#1e1e1e", fg="#d4d4d4",
                                font=("Courier New", 11),
                                yscrollcommand=sb.set, wrap="word",
                                state="disabled")
        self.log_text.pack(fill="both", expand=True, side="left")
        sb.config(command=self.log_text.yview)

        self.log_text.tag_config("THINK", foreground=ACCENT_PURPLE)
        self.log_text.tag_config("TOOL",  foreground=ACCENT_CYAN)
        self.log_text.tag_config("FILE_NEW",  foreground="#2ecc71")
        self.log_text.tag_config("FILE_EDIT", foreground=ACCENT_BLUE)
        self.log_text.tag_config("CMD",   foreground=ACCENT_ORANGE)
        self.log_text.tag_config("ERROR", foreground=ACCENT_RED)
        self.log_text.tag_config("NORMAL", foreground="#d4d4d4")

    def log_agent_action(self, action_type, message):
        if action_type == "ERROR":
            self.retry_count += 1
            self.lbl_retry.config(text=f"🔄 Số lần sửa lỗi: {self.retry_count}")
        elif action_type == "TOOL":
            self.tool_calls += 1
            self.lbl_tools.config(text=f"🛠️ Tool đã gọi: {self.tool_calls}")
        elif action_type == "FILE_NEW":
            self.files_created += 1
            self.lbl_files.config(text=f"📂 File đã tạo: {self.files_created}")

        prefixes = {
            "THINK": "[🤔 AI ĐANG NGHĨ]: ",
            "TOOL":  "[🛠️ AI GỌI TOOL]: ",
            "FILE_NEW":  "[📂 AI TẠO FILE]: ",
            "FILE_EDIT": "[📝 AI SỬA FILE]: ",
            "CMD":   "[💻 AI CHẠY LỆNH]: ",
            "ERROR": "[⚠️ AI ĐỌC LỖI / BUG]: ",
            "NORMAL": "[📝] "
        }
        prefix = prefixes.get(action_type, "")

        def _append():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"{prefix}{message}\n", action_type)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        self.after(0, _append)

    def clear_log(self):
        self.retry_count = 0
        self.tool_calls = 0
        self.files_created = 0
        self.lbl_retry.config(text="🔄 Số lần sửa lỗi: 0")
        self.lbl_tools.config(text="🛠️ Tool đã gọi: 0")
        self.lbl_files.config(text="📂 File đã tạo: 0")
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")


# ════════════════════════════════════════════════════════════
#  MAIN ListView
# ════════════════════════════════════════════════════════════

class ListView(tk.Frame):

    def __init__(self, parent, controller=None):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self.orchestrator = None
        self._file_contents: dict = {}
        self._diff_history: dict = {}
        self._build()

    def _build(self):
        # Tab bar — thêm tab CMD Observer
        tab_bar = tk.Frame(self, bg="#0d0e15", height=36)
        tab_bar.pack(fill="x")
        tab_bar.pack_propagate(False)

        self._tab_btns = {}
        for tab_id, label in [
            ("activity", "🧭 Hoạt động AI"),
            ("cmd",      "💻 CMD Observer"),   # ← MỚI
            ("log",      "🖥️ Log Console"),
        ]:
            btn = tk.Button(tab_bar, text=label, bg="#0d0e15", fg=TEXT_SEC,
                            relief="flat", bd=0, padx=14, pady=6,
                            font=("Helvetica", 9), cursor="hand2",
                            command=lambda t=tab_id: self._show_tab(t))
            btn.pack(side="left")
            self._tab_btns[tab_id] = btn

        self._container = tk.Frame(self, bg=BG_DARK)
        self._container.pack(fill="both", expand=True)

        # Tab 1: Activity
        self._activity_panel = tk.Frame(self._container, bg=BG_DARK)
        paned = tk.PanedWindow(self._activity_panel, orient="horizontal",
                               bg=BORDER_COLOR, sashwidth=4, bd=0)
        paned.pack(fill="both", expand=True)
        self._tree_panel = FileTreePanel(paned, on_select=self._on_file_selected,
                                         width=280)
        self._diff_panel = DiffViewerPanel(paned)
        paned.add(self._tree_panel, minsize=200)
        paned.add(self._diff_panel, minsize=400)

        activity_status = tk.Frame(self._activity_panel, bg="#0a0b10", height=22)
        activity_status.pack(fill="x", side="bottom")
        activity_status.pack_propagate(False)
        self._activity_status_var = tk.StringVar(value="Chưa có hoạt động.")
        tk.Label(activity_status, textvariable=self._activity_status_var,
                 fg=TEXT_SEC, bg="#0a0b10",
                 font=("Helvetica", 8)).pack(side="left", padx=10)

        # Tab 2: CMD Observer ← MỚI
        self._cmd_panel = CmdObserverPanel(self._container)

        # Tab 3: Log Console
        self._log_panel = LogConsolePanel(self._container)

        self._panels = {
            "activity": self._activity_panel,
            "cmd":      self._cmd_panel,
            "log":      self._log_panel,
        }
        self._show_tab("activity")

    def _show_tab(self, tab_id: str):
        for tid, panel in self._panels.items():
            panel.pack_forget()
            self._tab_btns[tid].configure(bg="#0d0e15", fg=TEXT_SEC,
                                          font=("Helvetica", 9))
        self._panels[tab_id].pack(fill="both", expand=True)
        self._tab_btns[tab_id].configure(bg=BG_TOPBAR, fg=ACCENT_BLUE,
                                         font=("Helvetica", 9, "bold"))

    def _on_file_selected(self, filepath: str):
        meta = self._tree_panel.get_file_meta(filepath)
        diff = self._diff_history.get(filepath)
        if diff:
            self._diff_panel.show_diff(filepath, diff["old"], diff["new"], meta)
        else:
            self._diff_panel.clear()

    # ════════════════════════════════════════════════════════
    #  PUBLIC API — thread-safe
    # ════════════════════════════════════════════════════════

    def set_orchestrator(self, orchestrator):
        self.orchestrator = orchestrator

    # ── File API ─────────────────────────────────────────────
    def record_file_write(self, filepath: str, old_content: str,
                          new_content: str, agent_id: str = ""):
        def _do():
            self._file_contents[filepath] = new_content
            self._diff_history[filepath] = {
                "old": old_content, "new": new_content,
                "meta": {"agent": agent_id, "ts": _now_str()},
            }
            self._tree_panel.touch_file(filepath, "EDIT", agent_id)
            self._activity_status_var.set(
                f"✏️ {agent_id or 'AI'} vừa sửa {filepath} lúc {_now_str()}")
            self._diff_panel.show_diff(filepath, old_content, new_content,
                                       {"agent": agent_id, "ts": _now_str()})
        self.after(0, _do)

    def record_file_create(self, filepath: str, content: str, agent_id: str = ""):
        def _do():
            self._file_contents[filepath] = content
            self._diff_history[filepath] = {
                "old": "", "new": content,
                "meta": {"agent": agent_id, "ts": _now_str()},
            }
            self._tree_panel.touch_file(filepath, "CREATE", agent_id)
            self._activity_status_var.set(
                f"🆕 {agent_id or 'AI'} vừa tạo {filepath} lúc {_now_str()}")
            self._diff_panel.show_diff(filepath, "", content,
                                       {"agent": agent_id, "ts": _now_str()})
            self.log_agent_action("FILE_NEW", filepath)
        self.after(0, _do)

    def record_file_delete(self, filepath: str, agent_id: str = ""):
        def _do():
            old = self._file_contents.get(filepath, "")
            self._diff_history[filepath] = {
                "old": old, "new": "",
                "meta": {"agent": agent_id, "ts": _now_str()},
            }
            self._tree_panel.touch_file(filepath, "DELETE", agent_id)
            self._activity_status_var.set(
                f"🗑️ {agent_id or 'AI'} vừa xóa {filepath} lúc {_now_str()}")
        self.after(0, _do)

    def clear_files(self):
        def _do():
            self._tree_panel.clear()
            self._diff_panel.clear()
            self._file_contents.clear()
            self._diff_history.clear()
            self._activity_status_var.set("Đã xóa toàn bộ lịch sử file.")
        self.after(0, _do)

    # ── CMD API ← MỚI ────────────────────────────────────────
    def push_cmd_event(self, agent_id: str, command: str,
                       status: str = "running"):
        """TelemetryBridge gọi khi AI bắt đầu chạy lệnh CMD"""
        self.after(0, lambda: self._cmd_panel.push_cmd_event(
            agent_id, command, status))

    def push_cmd_result(self, agent_id: str, output: str, success: bool = True):
        """TelemetryBridge gọi khi lệnh CMD trả về kết quả"""
        self.after(0, lambda: self._cmd_panel.push_cmd_result(
            agent_id, output, success))

    # ── Log API — tương thích ngược ──────────────────────────
    def log_agent_action(self, action_type, message):
        self._log_panel.log_agent_action(action_type, message)

    def clear_log(self):
        self._log_panel.clear_log()
