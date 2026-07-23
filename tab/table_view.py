# tab/table_view.py
# ============================================================
#  TABLE VIEW — REALTIME AGENT MONITORING DASHBOARD
#  Gồm:
#    1. Realtime Agent Dashboard     (AgentDashboardPanel)
#    2. Live Event Console           (EventConsolePanel)
#    3. Workflow Visualization       (WorkflowPanel)
#    4. Metrics Panel                (MetricsPanel)
#    5. Runtime Monitor              (RuntimeMonitorPanel)
#    + Dark Theme + Animation + MVC API  (không có logic CrewAI)
# ============================================================

import tkinter as tk
from tkinter import ttk
import time
import math
import threading
from datetime import datetime
from collections import deque
from typing import Optional, Callable

from tab.config import (
    BG_DARK, BG_TOPBAR, ACCENT_BLUE, ACCENT_GRN,
    TEXT_PRI, TEXT_SEC, BG_BTN,
)

# ── Màu mở rộng ─────────────────────────────────────────────
ACCENT_ORANGE  = "#e67e22"
ACCENT_RED     = "#e74c3c"
ACCENT_PURPLE  = "#9b59b6"
ACCENT_CYAN    = "#1abc9c"
ACCENT_YELLOW  = "#f1c40f"
BG_CARD        = "#1a1d2e"
BG_PANEL       = "#141622"
BG_ROW_ODD    = "#171a27"
BG_ROW_EVEN   = "#1c1f30"
BORDER_COLOR   = "#2a2d42"

ROLE_COLORS = {
    "Manager":    "#c0392b",
    "Researcher": "#2980b9",
    "Coder":      "#27ae60",
    "Tester":     "#8e44ad",
    "Analyst":    "#e67e22",
    "Designer":   "#16a085",
    "Writer":     "#d35400",
}

STATUS_COLORS = {
    "running":  ACCENT_ORANGE,
    "done":     ACCENT_GRN,
    "error":    ACCENT_RED,
    "waiting":  "#5d6d7e",
    "thinking": ACCENT_CYAN,
    "stopped":  ACCENT_RED,
}

EVENT_ICONS = {
    "AGENT_START":  "🟢",
    "AGENT_STATUS": "🔵",
    "AGENT_DONE":   "✅",
    "AGENT_ERROR":  "❌",
    "TOOL_START":   "🔧",
    "TOOL_DONE":    "🔩",
    "MESSAGE":      "💬",
    "PLAN":         "📋",
    "SYSTEM":       "⚙️",
    "LLM_CALL":     "🧠",
    "WARNING":      "⚠️",
}


# ════════════════════════════════════════════════════════════
#  UTILS
# ════════════════════════════════════════════════════════════

def _fmt_elapsed(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m}m{s:02d}s"
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m"


def _now_str() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _role_color(role: str) -> str:
    return ROLE_COLORS.get(role, ACCENT_BLUE)


def _fade(hex_color: str, alpha: float, bg: str = BG_CARD) -> str:
    """
    Tkinter KHÔNG hỗ trợ hex 8 ký tự (#rrggbbaa). Hàm này blend màu
    hex_color với nền bg theo alpha (0.0–1.0) và trả về hex 6 ký tự
    hợp lệ, mô phỏng hiệu ứng trong suốt.
    """
    hex_color = hex_color.lstrip("#")
    bg = bg.lstrip("#")
    r1, g1, b1 = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    r2, g2, b2 = int(bg[0:2], 16), int(bg[2:4], 16), int(bg[4:6], 16)
    r = round(r1 * alpha + r2 * (1 - alpha))
    g = round(g1 * alpha + g2 * (1 - alpha))
    b = round(b1 * alpha + b2 * (1 - alpha))
    return f"#{r:02x}{g:02x}{b:02x}"


# ════════════════════════════════════════════════════════════
#  SECTION HEADER
# ════════════════════════════════════════════════════════════

class SectionHeader(tk.Frame):
    def __init__(self, parent, title: str, icon: str = "", badge: str = "", **kw):
        super().__init__(parent, bg=BG_PANEL, **kw)
        row = tk.Frame(self, bg=BG_PANEL)
        row.pack(fill="x", padx=10, pady=(8, 4))
        tk.Label(row, text=f"{icon}  {title}", fg=ACCENT_BLUE, bg=BG_PANEL,
                 font=("Helvetica", 10, "bold")).pack(side="left")
        self._badge_var = tk.StringVar(value=badge)
        self._badge_lbl = tk.Label(row, textvariable=self._badge_var,
                                   fg=ACCENT_ORANGE, bg=BG_PANEL,
                                   font=("Helvetica", 9, "bold"))
        self._badge_lbl.pack(side="left", padx=8)
        # Slot for extra widgets on right
        self.right_frame = tk.Frame(row, bg=BG_PANEL)
        self.right_frame.pack(side="right")
        # Separator line
        sep = tk.Frame(self, bg=BORDER_COLOR, height=1)
        sep.pack(fill="x", padx=6)

    def set_badge(self, text: str):
        self._badge_var.set(text)


# ════════════════════════════════════════════════════════════
#  1. REALTIME AGENT DASHBOARD PANEL
# ════════════════════════════════════════════════════════════

class AgentDashboardPanel(tk.Frame):
    """Bảng danh sách agent với trạng thái realtime, pulse animation."""

    COLUMNS = [
        ("id",      "ID",          6,  "center"),
        ("name",    "Tên Agent",   18, "w"),
        ("role",    "Vai trò",     12, "center"),
        ("status",  "Trạng thái", 20, "center"),
        ("task",    "Công việc",  28, "w"),
        ("elapsed", "Thời gian",   8, "center"),
        ("done",    "Done",        5, "center"),
    ]

    def __init__(self, parent, controller=None, **kw):
        super().__init__(parent, bg=BG_PANEL, **kw)
        self.controller = controller
        self._agents: dict[str, dict] = {}   # agent_id → data dict
        self._pulse_state: dict[str, bool] = {}
        self._build()
        self._start_clock()

    # ── Build ────────────────────────────────────────────────
    def _build(self):
        self._hdr = SectionHeader(self, "REALTIME AGENT DASHBOARD", icon="👥")
        self._hdr.pack(fill="x")

        # Column headers
        hdr_row = tk.Frame(self, bg="#0d0e15")
        hdr_row.pack(fill="x", padx=4)
        for col_id, col_name, col_w, col_anchor in self.COLUMNS:
            tk.Label(hdr_row, text=col_name, fg=TEXT_SEC, bg="#0d0e15",
                     font=("Helvetica", 8, "bold"), width=col_w,
                     anchor=col_anchor).pack(side="left", padx=(6, 0), pady=4)

        # Scrollable canvas
        container = tk.Frame(self, bg=BG_DARK, height=200)
        container.pack(fill="x", padx=4)
        container.pack_propagate(False)

        self._canvas = tk.Canvas(container, bg=BG_DARK, bd=0,
                                 highlightthickness=0)
        sb = tk.Scrollbar(container, orient="vertical",
                          command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._rows_frame = tk.Frame(self._canvas, bg=BG_DARK)
        self._win_id = self._canvas.create_window(
            (0, 0), window=self._rows_frame, anchor="nw")
        self._rows_frame.bind("<Configure>",
                              lambda e: self._canvas.configure(
                                  scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>",
                          lambda e: self._canvas.itemconfig(
                              self._win_id, width=e.width))

        # Row widget registry
        self._row_widgets: dict[str, dict] = {}

    def _start_clock(self):
        """Update elapsed timers every second."""
        self._tick()

    def _tick(self):
        now = datetime.now()
        for aid, data in self._agents.items():
            if data.get("active", True) and aid in self._row_widgets:
                start = data.get("start_time", now)
                elapsed = int((now - start).total_seconds())
                w = self._row_widgets[aid]
                if "elapsed_var" in w:
                    w["elapsed_var"].set(_fmt_elapsed(elapsed))
        self.after(1000, self._tick)

    # ── Public API ───────────────────────────────────────────
    def upsert_agent(self, agent_id: str, name: str, role: str,
                     status: str = "waiting", task: str = "",
                     tasks_done: int = 0, start_time: Optional[datetime] = None):
        """Thêm mới hoặc cập nhật agent. Thread-safe qua after()."""
        data = {
            "name": name, "role": role, "status": status,
            "task": task, "tasks_done": tasks_done,
            "start_time": start_time or datetime.now(),
            "active": status not in ("done", "error", "stopped"),
        }
        self._agents[agent_id] = data
        if agent_id in self._row_widgets:
            self._update_row_ui(agent_id, data)
        else:
            self._add_row_ui(agent_id, data)
        self._hdr.set_badge(f"{len(self._agents)} agents")

    def update_status(self, agent_id: str, status: str, task: str = ""):
        if agent_id not in self._agents:
            return
        self._agents[agent_id]["status"] = status
        if task:
            self._agents[agent_id]["task"] = task
        self._agents[agent_id]["active"] = status not in ("done","error","stopped")
        self._update_row_ui(agent_id, self._agents[agent_id])

    def increment_done(self, agent_id: str):
        if agent_id in self._agents:
            self._agents[agent_id]["tasks_done"] += 1
            self._update_row_ui(agent_id, self._agents[agent_id])

    def remove_agent(self, agent_id: str):
        self._agents.pop(agent_id, None)
        w = self._row_widgets.pop(agent_id, None)
        if w and "frame" in w:
            w["frame"].destroy()
        self._hdr.set_badge(f"{len(self._agents)} agents")

    def clear_all(self):
        for aid in list(self._row_widgets):
            w = self._row_widgets.pop(aid)
            if "frame" in w:
                w["frame"].destroy()
        self._agents.clear()
        self._hdr.set_badge("0 agents")

    # ── Internal row helpers ─────────────────────────────────
    def _add_row_ui(self, agent_id: str, data: dict):
        idx = len(self._row_widgets)
        bg = BG_ROW_ODD if idx % 2 == 0 else BG_ROW_EVEN

        frame = tk.Frame(self._rows_frame, bg=bg)
        frame.pack(fill="x", pady=1)

        role_color = _role_color(data["role"])
        status_color = STATUS_COLORS.get(data["status"].lower(), TEXT_SEC)

        # ID
        tk.Label(frame, text=agent_id, fg=TEXT_SEC, bg=bg,
                 font=("Consolas", 9), width=6, anchor="center").pack(side="left", padx=(6,0))

        # Name
        tk.Label(frame, text=data["name"], fg=TEXT_PRI, bg=bg,
                 font=("Helvetica", 9), width=18, anchor="w").pack(side="left", padx=4)

        # Role badge
        role_lbl = tk.Label(frame, text=f" {data['role']} ", fg="white",
                             bg=role_color, font=("Helvetica", 8, "bold"),
                             padx=4, pady=1)
        role_lbl.pack(side="left", padx=4)

        # Status with pulse dot
        status_var = tk.StringVar(value=data["status"])
        status_lbl = tk.Label(frame, textvariable=status_var,
                               fg=status_color, bg=bg,
                               font=("Helvetica", 9), width=20, anchor="center")
        status_lbl.pack(side="left", padx=4)

        # Task
        task_var = tk.StringVar(value=data["task"][:30])
        task_lbl = tk.Label(frame, textvariable=task_var,
                             fg="#aaaaaa", bg=bg,
                             font=("Helvetica", 8, "italic"), width=28, anchor="w")
        task_lbl.pack(side="left", padx=4)

        # Elapsed
        elapsed_var = tk.StringVar(value="0s")
        tk.Label(frame, textvariable=elapsed_var, fg=TEXT_SEC, bg=bg,
                 font=("Consolas", 8), width=8, anchor="center").pack(side="left", padx=4)

        # Tasks done
        done_var = tk.StringVar(value=str(data["tasks_done"]))
        tk.Label(frame, textvariable=done_var, fg=ACCENT_GRN, bg=bg,
                 font=("Helvetica", 9, "bold"), width=5, anchor="center").pack(side="left")

        self._row_widgets[agent_id] = {
            "frame": frame, "bg": bg,
            "status_var": status_var, "status_lbl": status_lbl,
            "task_var": task_var, "elapsed_var": elapsed_var,
            "done_var": done_var,
        }

    def _update_row_ui(self, agent_id: str, data: dict):
        w = self._row_widgets.get(agent_id)
        if not w:
            return
        status = data["status"]
        color = STATUS_COLORS.get(status.lower(), TEXT_SEC)
        w["status_var"].set(status)
        w["status_lbl"].configure(fg=color)
        task_text = data.get("task", "")
        w["task_var"].set(task_text[:30] + ("…" if len(task_text) > 30 else ""))
        w["done_var"].set(str(data.get("tasks_done", 0)))
        # Pulse animation for running agents
        if status.lower() in ("running", "thinking"):
            self._pulse_row(agent_id)

    def _pulse_row(self, agent_id: str):
        """Brief background flash to signal activity."""
        w = self._row_widgets.get(agent_id)
        if not w:
            return
        frame = w["frame"]
        orig_bg = w["bg"]
        def _flash(n=0):
            if n >= 4 or agent_id not in self._row_widgets:
                frame.configure(bg=orig_bg)
                return
            flash_bg = "#1f2640" if n % 2 == 0 else orig_bg
            frame.configure(bg=flash_bg)
            self.after(120, lambda: _flash(n + 1))
        _flash()


# ════════════════════════════════════════════════════════════
#  2. LIVE EVENT CONSOLE PANEL
# ════════════════════════════════════════════════════════════

class EventConsolePanel(tk.Frame):
    """Console hiển thị event stream realtime với màu sắc theo loại."""

    MAX_LINES = 500

    def __init__(self, parent, controller=None, **kw):
        super().__init__(parent, bg=BG_PANEL, **kw)
        self.controller = controller
        self._line_count = 0
        self._filter_var = tk.StringVar(value="ALL")
        self._paused = False
        self._buffer: deque = deque(maxlen=self.MAX_LINES)
        self._build()

    def _build(self):
        hdr = SectionHeader(self, "LIVE EVENT CONSOLE", icon="📡")
        hdr.pack(fill="x")

        # Toolbar
        toolbar = tk.Frame(self, bg=BG_PANEL)
        toolbar.pack(fill="x", padx=8, pady=(2, 4))

        tk.Label(toolbar, text="Lọc:", fg=TEXT_SEC, bg=BG_PANEL,
                 font=("Helvetica", 8)).pack(side="left")

        filter_opts = ["ALL", "AGENT_START", "AGENT_STATUS", "AGENT_DONE",
                       "TOOL_START", "MESSAGE", "LLM_CALL", "WARNING", "SYSTEM"]
        filter_combo = ttk.Combobox(toolbar, textvariable=self._filter_var,
                                    values=filter_opts,
                                    font=("Helvetica", 8), width=14, state="readonly")
        filter_combo.pack(side="left", padx=4)
        filter_combo.bind("<<ComboboxSelected>>", lambda e: self._redraw())

        self._pause_btn = tk.Button(toolbar, text="⏸ Tạm dừng",
                                    bg=BG_BTN, fg=TEXT_SEC,
                                    relief="flat", bd=0, padx=8, pady=2,
                                    font=("Helvetica", 8), cursor="hand2",
                                    command=self._toggle_pause)
        self._pause_btn.pack(side="left", padx=6)

        tk.Button(toolbar, text="🗑 Xóa", bg=BG_BTN, fg=TEXT_SEC,
                  relief="flat", bd=0, padx=8, pady=2,
                  font=("Helvetica", 8), cursor="hand2",
                  command=self._clear).pack(side="left")

        self._count_lbl = tk.Label(toolbar, text="0 events",
                                   fg=TEXT_SEC, bg=BG_PANEL,
                                   font=("Helvetica", 8))
        self._count_lbl.pack(side="right")

        # Text widget
        txt_frame = tk.Frame(self, bg=BG_PANEL)
        txt_frame.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        self._text = tk.Text(txt_frame, bg="#080a0f", fg="#a8b2d8",
                             insertbackground=TEXT_PRI, bd=0,
                             font=("Consolas", 9), state="disabled",
                             wrap="word")
        sb = tk.Scrollbar(txt_frame, orient="vertical",
                          command=self._text.yview)
        self._text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._text.pack(side="left", fill="both", expand=True)

        # Text tags for coloring
        for evt, color in {
            "AGENT_START":  ACCENT_GRN,
            "AGENT_DONE":   ACCENT_CYAN,
            "AGENT_ERROR":  ACCENT_RED,
            "TOOL_START":   ACCENT_ORANGE,
            "TOOL_DONE":    ACCENT_YELLOW,
            "MESSAGE":      ACCENT_BLUE,
            "LLM_CALL":     ACCENT_PURPLE,
            "WARNING":      ACCENT_YELLOW,
            "SYSTEM":       "#7f8c8d",
            "AGENT_STATUS": TEXT_SEC,
            "ts":           "#3d5a80",
            "icon":         TEXT_PRI,
        }.items():
            self._text.tag_configure(evt, foreground=color)

    def _toggle_pause(self):
        self._paused = not self._paused
        self._pause_btn.configure(
            text="▶ Tiếp tục" if self._paused else "⏸ Tạm dừng",
            fg=ACCENT_ORANGE if self._paused else TEXT_SEC)

    # ── Public API ───────────────────────────────────────────
    def push_event(self, event_type: str, agent_id: str = "",
                   message: str = "", **kwargs):
        """Thread-safe — gọi từ bất kỳ thread nào."""
        entry = {
            "type": event_type, "agent_id": agent_id,
            "message": message, "ts": _now_str(), **kwargs,
        }
        self._buffer.append(entry)
        self.after(0, lambda: self._render_entry(entry))

    def _render_entry(self, entry: dict):
        if self._paused:
            return
        f = self._filter_var.get()
        if f != "ALL" and entry["type"] != f:
            return
        icon = EVENT_ICONS.get(entry["type"], "•")
        ts   = entry["ts"]
        aid  = f"[{entry['agent_id']}] " if entry["agent_id"] else ""
        msg  = entry["message"]
        evt  = entry["type"]

        self._text.configure(state="normal")
        self._text.insert("end", ts + " ", "ts")
        self._text.insert("end", icon + " ", "icon")
        self._text.insert("end", aid + msg + "\n", evt)
        self._text.see("end")
        self._text.configure(state="disabled")

        self._line_count += 1
        self._count_lbl.configure(text=f"{self._line_count} events")

        # Prune to MAX_LINES
        lines = int(self._text.index("end-1c").split(".")[0])
        if lines > self.MAX_LINES:
            self._text.configure(state="normal")
            self._text.delete("1.0", f"{lines - self.MAX_LINES}.0")
            self._text.configure(state="disabled")

    def _redraw(self):
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")
        f = self._filter_var.get()
        for entry in self._buffer:
            if f == "ALL" or entry["type"] == f:
                self._render_entry(entry)

    def _clear(self):
        self._buffer.clear()
        self._line_count = 0
        self._count_lbl.configure(text="0 events")
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")


# ════════════════════════════════════════════════════════════
#  3. WORKFLOW VISUALIZATION PANEL
# ════════════════════════════════════════════════════════════

class WorkflowPanel(tk.Frame):
    """Vẽ pipeline dag với animation chạy từ node này → node khác."""

    NODE_W, NODE_H = 110, 44
    H_GAP, V_GAP   = 60, 80
    MARGIN          = 30

    def __init__(self, parent, controller=None, **kw):
        super().__init__(parent, bg=BG_PANEL, **kw)
        self.controller = controller
        self._nodes: list[dict] = []       # {id, label, role, status, col, row}
        self._edges: list[tuple] = []      # (src_id, dst_id)
        self._anim_edge: Optional[tuple]  = None
        self._anim_progress: float        = 0.0
        self._build()

    def _build(self):
        hdr = SectionHeader(self, "WORKFLOW VISUALIZATION", icon="🔗")
        hdr.pack(fill="x")
        tk.Button(hdr.right_frame, text="↺ Làm mới", bg=BG_BTN,
                  fg=TEXT_SEC, relief="flat", bd=0, padx=8,
                  font=("Helvetica", 8), cursor="hand2",
                  command=self.redraw).pack(side="right")

        self._canvas = tk.Canvas(self, bg=BG_PANEL, bd=0,
                                 highlightthickness=0, height=220)
        self._canvas.pack(fill="both", expand=True, padx=4, pady=(2, 6))
        self._canvas.bind("<Configure>", lambda e: self.redraw())

    # ── Public API ───────────────────────────────────────────
    def set_workflow(self, nodes: list[dict], edges: list[tuple]):
        """
        nodes: [{id, label, role, status}]  status: waiting|running|done|error
        edges: [(src_id, dst_id), ...]
        """
        self._nodes = nodes
        self._edges = edges
        self._layout()
        self.redraw()

    def update_node_status(self, node_id: str, status: str):
        for n in self._nodes:
            if n["id"] == node_id:
                n["status"] = status
        self.redraw()

    def animate_edge(self, src_id: str, dst_id: str):
        """Chạy animation packet chạy dọc cạnh nối."""
        self._anim_edge = (src_id, dst_id)
        self._anim_progress = 0.0
        self._run_anim()

    # ── Layout ───────────────────────────────────────────────
    def _layout(self):
        """Tự động xếp theo cột từ edges (topological order)."""
        in_degree = {n["id"]: 0 for n in self._nodes}
        children  = {n["id"]: [] for n in self._nodes}
        for src, dst in self._edges:
            in_degree[dst] = in_degree.get(dst, 0) + 1
            children[src].append(dst)

        col_map: dict[str, int] = {}
        queue = [n["id"] for n in self._nodes if in_degree.get(n["id"],0) == 0]
        col = 0
        while queue:
            next_q = []
            for nid in queue:
                col_map[nid] = col
                for child in children.get(nid, []):
                    in_degree[child] -= 1
                    if in_degree[child] == 0:
                        next_q.append(child)
            queue = next_q
            col += 1

        # Assign rows within same column
        col_rows: dict[int, int] = {}
        for n in self._nodes:
            c = col_map.get(n["id"], 0)
            n["col"] = c
            n["row"] = col_rows.get(c, 0)
            col_rows[c] = col_rows.get(c, 0) + 1

    def _node_center(self, n: dict) -> tuple[int, int]:
        x = self.MARGIN + n["col"] * (self.NODE_W + self.H_GAP) + self.NODE_W // 2
        y = self.MARGIN + n["row"] * (self.NODE_H + self.V_GAP) + self.NODE_H // 2
        return x, y

    # ── Draw ─────────────────────────────────────────────────
    def redraw(self):
        c = self._canvas
        c.delete("all")
        if not self._nodes:
            c.create_text(c.winfo_width()//2 or 200, 100,
                          text="Chưa có workflow", fill=TEXT_SEC,
                          font=("Helvetica", 10))
            return

        # Draw edges first
        node_map = {n["id"]: n for n in self._nodes}
        for src_id, dst_id in self._edges:
            if src_id not in node_map or dst_id not in node_map:
                continue
            x1, y1 = self._node_center(node_map[src_id])
            x2, y2 = self._node_center(node_map[dst_id])
            c.create_line(x1, y1, x2, y2, fill=BORDER_COLOR,
                          width=2, arrow="last", arrowshape=(10, 12, 4))

        # Draw animated packet
        if self._anim_edge:
            ae_src, ae_dst = self._anim_edge
            if ae_src in node_map and ae_dst in node_map:
                ax1, ay1 = self._node_center(node_map[ae_src])
                ax2, ay2 = self._node_center(node_map[ae_dst])
                p = self._anim_progress
                px = ax1 + (ax2 - ax1) * p
                py = ay1 + (ay2 - ay1) * p
                c.create_oval(px-6, py-6, px+6, py+6,
                              fill=ACCENT_CYAN, outline="")

        # Draw nodes
        for n in self._nodes:
            x, y = self._node_center(n)
            x0, y0 = x - self.NODE_W//2, y - self.NODE_H//2
            x1, y1 = x + self.NODE_W//2, y + self.NODE_H//2
            status  = n.get("status", "waiting")
            outline = STATUS_COLORS.get(status, BORDER_COLOR)
            fill    = _fade(_role_color(n.get("role","")), 0.2, BG_CARD)  # translucent

            c.create_rectangle(x0, y0, x1, y1, fill=BG_CARD,
                                outline=outline, width=2)
            # Glow effect for running
            if status == "running":
                c.create_rectangle(x0-2, y0-2, x1+2, y1+2,
                                   fill="", outline=_fade(ACCENT_ORANGE, 0.4, BG_PANEL), width=1)
            # Role chip
            role_color = _role_color(n.get("role", ""))
            c.create_rectangle(x0, y0, x0+4, y1, fill=role_color, outline="")
            # Label
            c.create_text(x+2, y-8, text=n.get("label", n["id"]),
                          fill=TEXT_PRI, font=("Helvetica", 9, "bold"),
                          anchor="center", width=self.NODE_W - 16)
            # Status text
            c.create_text(x+2, y+10, text=status,
                          fill=STATUS_COLORS.get(status, TEXT_SEC),
                          font=("Helvetica", 7), anchor="center")

    # ── Animation ────────────────────────────────────────────
    def _run_anim(self):
        if not self._anim_edge:
            return
        self._anim_progress += 0.05
        self.redraw()
        if self._anim_progress >= 1.0:
            self._anim_edge = None
        else:
            self.after(30, self._run_anim)


# ════════════════════════════════════════════════════════════
#  4. METRICS PANEL
# ════════════════════════════════════════════════════════════

class MetricsPanel(tk.Frame):
    """Hiển thị KPI cards + sparkline mini chart."""

    def __init__(self, parent, controller=None, **kw):
        super().__init__(parent, bg=BG_PANEL, **kw)
        self.controller = controller
        self._metrics: dict[str, dict] = {}
        self._history: dict[str, deque] = {}
        self._build()

    def _build(self):
        hdr = SectionHeader(self, "METRICS PANEL", icon="📊")
        hdr.pack(fill="x")

        self._cards_frame = tk.Frame(self, bg=BG_PANEL)
        self._cards_frame.pack(fill="x", padx=8, pady=(4, 8))

        # Sparkline canvas
        spark_hdr = tk.Frame(self, bg=BG_PANEL)
        spark_hdr.pack(fill="x", padx=8)
        tk.Label(spark_hdr, text="Lịch sử Tasks/phút", fg=TEXT_SEC,
                 bg=BG_PANEL, font=("Helvetica", 8)).pack(side="left")

        self._spark_canvas = tk.Canvas(self, bg=BG_CARD, height=60,
                                       bd=0, highlightthickness=0)
        self._spark_canvas.pack(fill="x", padx=8, pady=(2, 6))
        self._spark_canvas.bind("<Configure>", lambda e: self._redraw_spark())

        self._task_history: deque = deque([0] * 30, maxlen=30)

    # ── Public API ───────────────────────────────────────────
    def set_metric(self, key: str, label: str, value,
                   unit: str = "", color: str = ACCENT_BLUE,
                   icon: str = ""):
        """Tạo/cập nhật 1 KPI card."""
        formatted = f"{value}{unit}"
        if key in self._metrics and "var" in self._metrics[key]:
            # Key đã có — chỉ update value
            self._metrics[key]["var"].set(formatted)
            self._metrics[key]["value"] = value
        else:
            # Key chưa có — khởi tạo dict TRƯỚC rồi mới gọi _add_card
            if key not in self._metrics:
                self._metrics[key] = {}
            self._add_card(key, label, formatted, color, icon)
            # _add_card đã gán self._metrics[key]["var"]
            # Chỉ update thêm các field metadata
            self._metrics[key]["label"] = label
            self._metrics[key]["value"] = value
            self._metrics[key]["unit"]  = unit
            self._metrics[key]["color"] = color
        if key not in self._history:
            self._history[key] = deque(maxlen=30)
        self._history[key].append(value)

    def push_task_sample(self, count: int):
        """Push số task/phút vào sparkline."""
        self._task_history.append(count)
        self._redraw_spark()

    # ── Internal ─────────────────────────────────────────────
    def _add_card(self, key: str, label: str, value_str: str,
                  color: str, icon: str):
        card = tk.Frame(self._cards_frame, bg=BG_CARD,
                        highlightbackground=color,
                        highlightthickness=1, padx=12, pady=10)
        card.pack(side="left", padx=(0, 8), pady=4, fill="y")

        top_row = tk.Frame(card, bg=BG_CARD)
        top_row.pack(fill="x")
        tk.Label(top_row, text=icon, fg=color, bg=BG_CARD,
                 font=("Helvetica", 14)).pack(side="left")
        tk.Label(top_row, text=label, fg=TEXT_SEC, bg=BG_CARD,
                 font=("Helvetica", 8)).pack(side="left", padx=4)

        var = tk.StringVar(value=value_str)
        tk.Label(card, textvariable=var, fg=color, bg=BG_CARD,
                 font=("Helvetica", 20, "bold")).pack(anchor="w", pady=(4, 0))
        self._metrics[key] = self._metrics.get(key, {})
        self._metrics[key]["var"] = var

    def _redraw_spark(self):
        c = self._spark_canvas
        c.delete("all")
        w, h = c.winfo_width() or 400, c.winfo_height() or 60
        data = list(self._task_history)
        if not data or max(data) == 0:
            return
        maxv = max(data) or 1
        pts = []
        n = len(data)
        for i, v in enumerate(data):
            x = int(i * w / (n - 1)) if n > 1 else w // 2
            y = int(h - (v / maxv) * (h - 8)) - 4
            pts.append((x, y))

        # Fill area
        poly = [0, h] + [coord for p in pts for coord in p] + [w, h]
        c.create_polygon(poly, fill=_fade(ACCENT_BLUE, 0.2, BG_CARD), outline="")
        # Line
        if len(pts) >= 2:
            flat = [coord for p in pts for coord in p]
            c.create_line(flat, fill=ACCENT_BLUE, width=2, smooth=True)
        # Dot at latest
        if pts:
            lx, ly = pts[-1]
            c.create_oval(lx-3, ly-3, lx+3, ly+3,
                          fill=ACCENT_CYAN, outline="")


# ════════════════════════════════════════════════════════════
#  5. RUNTIME MONITOR PANEL
# ════════════════════════════════════════════════════════════

class RuntimeMonitorPanel(tk.Frame):
    """
    Hiển thị: CPU-like load bars cho từng agent,
    tổng uptime, token counter, đồng hồ hệ thống.
    """

    def __init__(self, parent, controller=None, **kw):
        super().__init__(parent, bg=BG_PANEL, **kw)
        self.controller     = controller
        self._start_time    = datetime.now()
        self._token_count   = 0
        self._call_count    = 0
        self._agent_loads:  dict[str, float] = {}   # agent_id → 0.0–1.0
        self._build()
        self._start_uptime_ticker()

    def _build(self):
        hdr = SectionHeader(self, "RUNTIME MONITOR", icon="⏱️")
        hdr.pack(fill="x")

        body = tk.Frame(self, bg=BG_PANEL)
        body.pack(fill="both", expand=True, padx=8, pady=(4, 6))

        # Left: system stats
        left = tk.Frame(body, bg=BG_CARD, padx=12, pady=10,
                        highlightbackground=BORDER_COLOR,
                        highlightthickness=1)
        left.pack(side="left", fill="y", padx=(0, 8))

        tk.Label(left, text="⚙️  SYSTEM", fg=ACCENT_CYAN, bg=BG_CARD,
                 font=("Helvetica", 9, "bold")).grid(row=0, column=0,
                 columnspan=2, sticky="w", pady=(0, 6))

        self._uptime_var = tk.StringVar(value="00:00:00")
        self._token_var  = tk.StringVar(value="0")
        self._call_var   = tk.StringVar(value="0")
        self._clock_var  = tk.StringVar(value=_now_str())

        for i, (lbl, var, color) in enumerate([
            ("Uptime",    self._uptime_var, ACCENT_GRN),
            ("Tokens",    self._token_var,  ACCENT_ORANGE),
            ("LLM Calls", self._call_var,   ACCENT_PURPLE),
            ("Giờ HT",    self._clock_var,  ACCENT_BLUE),
        ], start=1):
            tk.Label(left, text=lbl, fg=TEXT_SEC, bg=BG_CARD,
                     font=("Helvetica", 8)).grid(row=i, column=0, sticky="w", pady=2)
            tk.Label(left, textvariable=var, fg=color, bg=BG_CARD,
                     font=("Consolas", 11, "bold")).grid(row=i, column=1,
                     sticky="e", padx=(12, 0), pady=2)

        # Right: agent load bars
        right = tk.Frame(body, bg=BG_CARD, padx=12, pady=10,
                         highlightbackground=BORDER_COLOR,
                         highlightthickness=1)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(right, text="📶  AGENT LOAD", fg=ACCENT_CYAN, bg=BG_CARD,
                 font=("Helvetica", 9, "bold")).pack(anchor="w", pady=(0, 6))

        self._bars_frame = tk.Frame(right, bg=BG_CARD)
        self._bars_frame.pack(fill="both", expand=True)
        self._bar_widgets: dict[str, dict] = {}

    # ── Public API ───────────────────────────────────────────
    def set_agent_load(self, agent_id: str, load: float, label: str = ""):
        """load: 0.0–1.0"""
        self._agent_loads[agent_id] = max(0.0, min(1.0, load))
        if agent_id not in self._bar_widgets:
            self._add_bar(agent_id, label or agent_id)
        self._update_bar(agent_id)

    def add_tokens(self, count: int):
        self._token_count += count
        self._token_var.set(f"{self._token_count:,}")

    def add_llm_call(self):
        self._call_count += 1
        self._call_var.set(str(self._call_count))

    def reset_stats(self):
        self._start_time  = datetime.now()
        self._token_count = 0
        self._call_count  = 0
        self._token_var.set("0")
        self._call_var.set("0")

    # ── Internal ─────────────────────────────────────────────
    def _add_bar(self, agent_id: str, label: str):
        row = tk.Frame(self._bars_frame, bg=BG_CARD)
        row.pack(fill="x", pady=2)

        tk.Label(row, text=label[:12], fg=TEXT_SEC, bg=BG_CARD,
                 font=("Helvetica", 8), width=12, anchor="w").pack(side="left")

        bar_bg = tk.Frame(row, bg="#1e2030", height=14,
                          highlightbackground=BORDER_COLOR,
                          highlightthickness=1)
        bar_bg.pack(side="left", fill="x", expand=True, padx=(4, 4))
        bar_bg.pack_propagate(False)

        bar_fill = tk.Frame(bar_bg, bg=ACCENT_GRN, height=12)
        bar_fill.place(x=0, y=1, relwidth=0.0, height=12)

        pct_var = tk.StringVar(value="0%")
        tk.Label(row, textvariable=pct_var, fg=TEXT_SEC, bg=BG_CARD,
                 font=("Consolas", 8), width=5).pack(side="right")

        self._bar_widgets[agent_id] = {
            "bar_bg": bar_bg, "bar_fill": bar_fill, "pct_var": pct_var,
        }

    def _update_bar(self, agent_id: str):
        w   = self._bar_widgets.get(agent_id)
        if not w:
            return
        load = self._agent_loads.get(agent_id, 0.0)
        color = (ACCENT_RED if load > 0.8
                 else ACCENT_ORANGE if load > 0.5
                 else ACCENT_GRN)
        w["bar_fill"].place(relwidth=load)
        w["bar_fill"].configure(bg=color)
        w["pct_var"].set(f"{int(load*100)}%")

    def _start_uptime_ticker(self):
        def _tick():
            elapsed = int((datetime.now() - self._start_time).total_seconds())
            h, r = divmod(elapsed, 3600)
            m, s = divmod(r, 60)
            self._uptime_var.set(f"{h:02d}:{m:02d}:{s:02d}")
            self._clock_var.set(_now_str())
            self.after(1000, _tick)
        _tick()


# ════════════════════════════════════════════════════════════
#  MAIN TableView — ghép 5 panel + tab switching
# ════════════════════════════════════════════════════════════

class TableView(tk.Frame):
    """
    View gốc được mount bởi MainApp.
    Cung cấp toàn bộ API để controller gọi vào (MVC pattern).
    Không chứa bất kỳ logic CrewAI / AI nào.
    """

    def __init__(self, parent, controller=None):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self._build()

    # ── Build layout ─────────────────────────────────────────
    def _build(self):
        # Top title bar
        title_bar = tk.Frame(self, bg=BG_TOPBAR, height=38)
        title_bar.pack(fill="x")
        title_bar.pack_propagate(False)
        tk.Label(title_bar,
                 text="🖥️  REALTIME MONITORING DASHBOARD  —  MULTI-AGENT SYSTEM",
                 fg=TEXT_PRI, bg=BG_TOPBAR,
                 font=("Helvetica", 11, "bold")).pack(side="left", padx=16)
        self._session_lbl = tk.Label(title_bar, text="",
                                     fg=TEXT_SEC, bg=BG_TOPBAR,
                                     font=("Helvetica", 9))
        self._session_lbl.pack(side="right", padx=12)

        # Tab bar
        tab_bar = tk.Frame(self, bg="#0d0e15")
        tab_bar.pack(fill="x")
        self._tab_btns: dict[str, tk.Button] = {}
        self._panels: dict[str, tk.Frame] = {}
        self._active_tab = tk.StringVar(value="")
        for tab_id, label in [
            ("agents",   "👥 Agents"),
            ("console",  "📡 Console"),
            ("workflow", "🔗 Workflow"),
            ("metrics",  "📊 Metrics"),
            ("runtime",  "⏱️ Runtime"),
        ]:
            btn = tk.Button(tab_bar, text=label, bg="#0d0e15", fg=TEXT_SEC,
                            relief="flat", bd=0, padx=14, pady=6,
                            font=("Helvetica", 9),
                            cursor="hand2",
                            command=lambda t=tab_id: self._show_tab(t))
            btn.pack(side="left")
            self._tab_btns[tab_id] = btn

        # Panel container
        self._container = tk.Frame(self, bg=BG_DARK)
        self._container.pack(fill="both", expand=True)

        # Instantiate panels
        self._agent_panel   = AgentDashboardPanel(self._container, controller=self)
        self._console_panel = EventConsolePanel(self._container,   controller=self)
        self._workflow_panel = WorkflowPanel(self._container,      controller=self)
        self._metrics_panel = MetricsPanel(self._container,        controller=self)
        self._runtime_panel = RuntimeMonitorPanel(self._container, controller=self)

        self._panels = {
            "agents":   self._agent_panel,
            "console":  self._console_panel,
            "workflow": self._workflow_panel,
            "metrics":  self._metrics_panel,
            "runtime":  self._runtime_panel,
        }

        # Default tab
        self._show_tab("agents")

        # Bottom status bar
        status_bar = tk.Frame(self, bg="#0a0b10", height=22)
        status_bar.pack(fill="x", side="bottom")
        status_bar.pack_propagate(False)
        self._status_var = tk.StringVar(value="Sẵn sàng.")
        tk.Label(status_bar, textvariable=self._status_var,
                 fg=TEXT_SEC, bg="#0a0b10",
                 font=("Helvetica", 8)).pack(side="left", padx=10)
        self._status_dot = tk.Label(status_bar, text="●",
                                    fg="#3d5a80", bg="#0a0b10",
                                    font=("Helvetica", 10))
        self._status_dot.pack(side="right", padx=10)

    def _show_tab(self, tab_id: str):
        # Unpack all
        for tid, panel in self._panels.items():
            panel.pack_forget()
            self._tab_btns[tid].configure(
                bg="#0d0e15", fg=TEXT_SEC,
                font=("Helvetica", 9))
        # Pack selected
        self._panels[tab_id].pack(fill="both", expand=True)
        self._tab_btns[tab_id].configure(
            bg=BG_TOPBAR, fg=ACCENT_BLUE,
            font=("Helvetica", 9, "bold"))
        self._active_tab.set(tab_id)

    # ════════════════════════════════════════════════════════
    #  PUBLIC API — Controller gọi vào đây (thread-safe)
    # ════════════════════════════════════════════════════════

    # ── Session ──────────────────────────────────────────────
    def set_session_label(self, text: str):
        self.after(0, lambda: self._session_lbl.configure(text=text))

    def set_status(self, text: str, active: bool = False):
        def _do():
            self._status_var.set(text)
            self._status_dot.configure(
                fg=ACCENT_GRN if active else "#3d5a80")
        self.after(0, _do)

    # ── Agents ───────────────────────────────────────────────
    def upsert_agent(self, agent_id: str, name: str, role: str,
                     status: str = "waiting", task: str = "",
                     tasks_done: int = 0,
                     start_time: Optional[datetime] = None):
        self.after(0, lambda: self._agent_panel.upsert_agent(
            agent_id, name, role, status, task, tasks_done, start_time))

    def update_agent_status(self, agent_id: str, status: str, task: str = ""):
        self.after(0, lambda: self._agent_panel.update_status(
            agent_id, status, task))

    def increment_agent_done(self, agent_id: str):
        self.after(0, lambda: self._agent_panel.increment_done(agent_id))

    def remove_agent(self, agent_id: str):
        self.after(0, lambda: self._agent_panel.remove_agent(agent_id))

    def clear_agents(self):
        self.after(0, self._agent_panel.clear_all)

    # ── Events ───────────────────────────────────────────────
    def push_event(self, event_type: str, agent_id: str = "",
                   message: str = "", **kwargs):
        """Gọi từ bất kỳ thread nào — hiện thị trong Live Console."""
        self._console_panel.push_event(event_type, agent_id, message, **kwargs)

    def log(self, message: str, event_type: str = "SYSTEM"):
        self.push_event(event_type, message=message)

    # ── Workflow ─────────────────────────────────────────────
    def set_workflow(self, nodes: list, edges: list):
        self.after(0, lambda: self._workflow_panel.set_workflow(nodes, edges))

    def update_workflow_node(self, node_id: str, status: str):
        self.after(0, lambda: self._workflow_panel.update_node_status(
            node_id, status))

    def animate_workflow_edge(self, src_id: str, dst_id: str):
        self.after(0, lambda: self._workflow_panel.animate_edge(src_id, dst_id))

    # ── Metrics ──────────────────────────────────────────────
    def set_metric(self, key: str, label: str, value,
                   unit: str = "", color: str = ACCENT_BLUE, icon: str = ""):
        self.after(0, lambda: self._metrics_panel.set_metric(
            key, label, value, unit, color, icon))

    def push_task_sample(self, count: int):
        self.after(0, lambda: self._metrics_panel.push_task_sample(count))

    # ── Runtime ──────────────────────────────────────────────
    def set_agent_load(self, agent_id: str, load: float, label: str = ""):
        self.after(0, lambda: self._runtime_panel.set_agent_load(
            agent_id, load, label))

    def add_tokens(self, count: int):
        self.after(0, lambda: self._runtime_panel.add_tokens(count))

    def add_llm_call(self):
        self.after(0, self._runtime_panel.add_llm_call)

    def reset_runtime_stats(self):
        self.after(0, self._runtime_panel.reset_stats)