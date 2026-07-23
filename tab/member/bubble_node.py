"""
BubbleNode — đại diện cho MỘT bong bóng (1 "nhân sự AI": Giám đốc / Quản lý /
Nhân viên) được vẽ trên Canvas. Mỗi bong bóng biết cách:
  - tự vẽ mình (hình tròn + icon + tên + số tool đã gán)
  - kéo thả bằng chuột
  - trôi nổi nhẹ nhàng (idle animation) khi không bị kéo
  - highlight khi được chọn
"""
import math
import random
import time
import tkinter as tk

from tab.member import theme


class BubbleNode:
    _auto_id = 0

    def __init__(self, canvas, x, y, name, role="employee", parent_id=None):
        BubbleNode._auto_id += 1
        self.id = f"node_{BubbleNode._auto_id}_{int(time.time() * 1000)}"

        self.canvas = canvas
        self.x = x
        self.y = y
        self.name = name
        self.role = role if role in theme.ROLE_COLORS else "employee"
        self.parent_id = parent_id
        self.tools = []  # danh sách tên tool đã gán cho bong bóng này

        # -- Cấu hình chi tiết, chỉnh qua menu chuột trái "⚙️ Cài đặt" --
        self.llm_model = "gpt-4o-mini"
        self.temperature = 0.7
        self.system_prompt = ""

        self.radius = theme.ROLE_RADIUS.get(self.role, 34)
        self.color = theme.ROLE_COLORS.get(self.role, "#3DDC97")

        self.selected = False
        self.dragging = False
        self._drag_offset = (0, 0)

        # -- Cầu nối với CrewAI thật (gán bởi MemberBridge khi "Triển khai") --
        self.linked_agent_id = None   # id của Agent CrewAI thật tương ứng bubble này
        self.live_status = None       # "waiting" | "running" | "done" | "error"
        self._status_id = None        # canvas item: nhãn trạng thái dưới bubble
        self._tool_popup_id = None    # canvas item: popup "⚙️ tool đang chạy"
        self._tool_popup_after_id = None  # handle để hủy self.after cũ khi có tool mới

        # pha dao động riêng cho từng bong bóng để chúng không trôi cùng nhịp
        self._phase = random.uniform(0, math.tau)
        self._base_x = x
        self._base_y = y

        # các item id trên canvas
        self.circle_id = None
        self.icon_id = None
        self.name_id = None
        self.role_id = None
        self.badge_bg_id = None
        self.badge_text_id = None

        self._draw()
        self._bind_events()

    # ------------------------------------------------------------------ #
    # VẼ
    # ------------------------------------------------------------------ #
    def _draw(self):
        r = self.radius
        outline = theme.SELECT_BORDER if self.selected else theme.BORDER
        width = 3 if self.selected else 2

        self.circle_id = self.canvas.create_oval(
            self.x - r, self.y - r, self.x + r, self.y + r,
            fill=self.color, outline=outline, width=width,
            tags=("bubble", self.id),
        )
        icon = theme.ROLE_ICONS.get(self.role, "👤")
        self.icon_id = self.canvas.create_text(
            self.x, self.y - r * 0.28, text=icon, font=("Helvetica", int(r * 0.55)),
            tags=("bubble", self.id),
        )
        self.name_id = self.canvas.create_text(
            self.x, self.y + r * 0.35, text=self._short_name(), fill="#132030",
            font=theme.FONT_NODE_NAME, tags=("bubble", self.id),
        )
        self.role_id = self.canvas.create_text(
            self.x, self.y + r * 0.7, text=theme.ROLE_LABELS.get(self.role, ""),
            fill="#132030", font=theme.FONT_NODE_ROLE, tags=("bubble", self.id),
        )
        self._draw_badge()

    def _short_name(self):
        return self.name if len(self.name) <= 12 else self.name[:11] + "…"

    def _draw_badge(self):
        # số lượng tool đã gán, hiển thị như 1 huy hiệu nhỏ góc trên phải
        if self.badge_bg_id:
            self.canvas.delete(self.badge_bg_id)
            self.canvas.delete(self.badge_text_id)
            self.badge_bg_id = None
            self.badge_text_id = None
        if not self.tools:
            return
        r = self.radius
        bx = self.x + r * 0.72
        by = self.y - r * 0.72
        self.badge_bg_id = self.canvas.create_oval(
            bx - 10, by - 10, bx + 10, by + 10,
            fill="#FFD166", outline=theme.BORDER, tags=("bubble", self.id),
        )
        self.badge_text_id = self.canvas.create_text(
            bx, by, text=str(len(self.tools)), fill="#132030",
            font=("Helvetica", 8, "bold"), tags=("bubble", self.id),
        )

    # ------------------------------------------------------------------ #
    # DI CHUYỂN
    # ------------------------------------------------------------------ #
    def move_to(self, x, y):
        dx = x - self.x
        dy = y - self.y
        self.canvas.move(self.circle_id, dx, dy)
        self.canvas.move(self.icon_id, dx, dy)
        self.canvas.move(self.name_id, dx, dy)
        self.canvas.move(self.role_id, dx, dy)
        if self.badge_bg_id:
            self.canvas.move(self.badge_bg_id, dx, dy)
            self.canvas.move(self.badge_text_id, dx, dy)
        if self._status_id:
            self.canvas.move(self._status_id, dx, dy)
        if self._tool_popup_id:
            self.canvas.move(self._tool_popup_id, dx, dy)
        self.x = x
        self.y = y

    def idle_step(self, t):
        """Trôi nổi nhẹ như bong bóng bay — gọi định kỳ từ vòng lặp animation."""
        if self.dragging:
            self._base_x, self._base_y = self.x, self.y
            return
        offset_x = 3.0 * math.sin(t * 1.3 + self._phase)
        offset_y = 4.0 * math.cos(t * 1.0 + self._phase)
        self.move_to(self._base_x + offset_x, self._base_y + offset_y)

    def set_base_position(self, x, y):
        self._base_x, self._base_y = x, y
        self.move_to(x, y)

    # ------------------------------------------------------------------ #
    # SỰ KIỆN CHUỘT
    # ------------------------------------------------------------------ #
    def _bind_events(self):
        for item in (self.circle_id, self.icon_id, self.name_id, self.role_id):
            self.canvas.tag_bind(item, "<ButtonPress-1>", self._on_press)
            self.canvas.tag_bind(item, "<B1-Motion>", self._on_motion)
            self.canvas.tag_bind(item, "<ButtonRelease-1>", self._on_release)

    def _on_press(self, event):
        self.dragging = True
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        self._drag_offset = (cx - self.x, cy - self.y)
        self._press_pos = (event.x_root, event.y_root)
        self._press_moved = False
        if hasattr(self.canvas, "on_bubble_selected"):
            self.canvas.on_bubble_selected(self.id)

    def _on_motion(self, event):
        if not self.dragging:
            return
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        nx = cx - self._drag_offset[0]
        ny = cy - self._drag_offset[1]
        # Snap-to-grid: bong bóng tự "hít" vào lưới ẩn để sơ đồ thẳng hàng.
        nx = round(nx / theme.GRID_SIZE) * theme.GRID_SIZE
        ny = round(ny / theme.GRID_SIZE) * theme.GRID_SIZE
        self.move_to(nx, ny)
        self._base_x, self._base_y = nx, ny
        if hasattr(self.canvas, "on_bubble_moved"):
            self.canvas.on_bubble_moved(self.id)
        px, py = getattr(self, "_press_pos", (event.x_root, event.y_root))
        if math.hypot(event.x_root - px, event.y_root - py) > 4:
            self._press_moved = True

    def _on_release(self, event):
        self.dragging = False
        self._base_x, self._base_y = self.x, self.y
        # Click "sạch" (không kéo) -> mở menu ngữ cảnh Cài đặt/Xóa ngay tại
        # vị trí con trỏ chuột, thay vì chỉ chọn bong bóng.
        if not getattr(self, "_press_moved", False):
            self._show_context_menu(event)

    # ------------------------------------------------------------------ #
    # MENU NGỮ CẢNH (chuột trái): ⚙️ Cài đặt / 🗑️ Xóa
    # ------------------------------------------------------------------ #
    def _show_context_menu(self, event):
        menu = tk.Menu(
            self.canvas, tearoff=0, bg=theme.PANEL_BG, fg=theme.TEXT_PRI,
            activebackground=theme.ACCENT_BLUE, activeforeground=theme.TEXT_PRI,
            bd=0,
        )
        menu.add_command(label="⚙️  Cài đặt", command=lambda: self._trigger_context_action("settings"))
        menu.add_separator()
        menu.add_command(label="🗑️  Xóa", command=lambda: self._trigger_context_action("delete"))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _trigger_context_action(self, action):
        if hasattr(self.canvas, "on_bubble_context_action"):
            self.canvas.on_bubble_context_action(self.id, action)

    # ------------------------------------------------------------------ #
    # CHỌN / GÁN TOOL / XÓA
    # ------------------------------------------------------------------ #
    def set_selected(self, selected):
        self.selected = selected
        outline = theme.SELECT_BORDER if selected else theme.BORDER
        width = 3 if selected else 2
        self.canvas.itemconfig(self.circle_id, outline=outline, width=width)

    def add_tool(self, tool_name):
        if tool_name not in self.tools:
            self.tools.append(tool_name)
            self._draw_badge()

    def remove_tool(self, tool_name):
        if tool_name in self.tools:
            self.tools.remove(tool_name)
            self._draw_badge()

    def rename(self, new_name):
        self.name = new_name
        self.canvas.itemconfig(self.name_id, text=self._short_name())

    def change_role(self, new_role):
        """Đổi vai trò -> đổi màu/kích thước/icon. Vẽ lại toàn bộ item vì
        bán kính (radius) thay đổi theo role."""
        if new_role not in theme.ROLE_COLORS or new_role == self.role:
            return
        was_selected = self.selected
        for item in (self.circle_id, self.icon_id, self.name_id, self.role_id,
                     self.badge_bg_id, self.badge_text_id,
                     self._status_id, self._tool_popup_id):
            if item:
                self.canvas.delete(item)
        self.badge_bg_id = self.badge_text_id = None
        self._status_id = self._tool_popup_id = None

        self.role = new_role
        self.radius = theme.ROLE_RADIUS.get(new_role, 34)
        self.color = theme.ROLE_COLORS.get(new_role, "#3DDC97")

        self._draw()
        self._bind_events()
        if was_selected:
            self.set_selected(True)

    def set_llm_model(self, model_name):
        self.llm_model = model_name

    def set_temperature(self, temperature):
        self.temperature = temperature

    def set_system_prompt(self, prompt_text):
        self.system_prompt = prompt_text

    def destroy(self):
        for item in (self.circle_id, self.icon_id, self.name_id, self.role_id,
                     self.badge_bg_id, self.badge_text_id,
                     self._status_id, self._tool_popup_id):
            if item:
                self.canvas.delete(item)

    # ------------------------------------------------------------------ #
    # LIVE STATUS — cập nhật từ EventBus khi CrewAI thật đang chạy
    # ------------------------------------------------------------------ #
    def set_live_status(self, status: str):
        """
        Đổi màu viền + hiện nhãn trạng thái dưới bubble.
        status: "waiting" | "running" | "done" | "error"
        """
        self.live_status = status
        color = theme.STATUS_COLORS.get(status, self.color)
        width = 4 if status == "running" else 3
        self.canvas.itemconfig(self.circle_id, outline=color, width=width)

        if self._status_id:
            self.canvas.itemconfig(self._status_id, text=status, fill=color)
            self.canvas.coords(self._status_id, self.x, self.y + self.radius + 12)
        else:
            self._status_id = self.canvas.create_text(
                self.x, self.y + self.radius + 12, text=status, fill=color,
                font=("Helvetica", 8, "bold"), tags=("bubble", self.id),
            )

    def clear_live_status(self):
        self.live_status = None
        self.canvas.itemconfig(self.circle_id,
                                outline=theme.SELECT_BORDER if self.selected else theme.BORDER,
                                width=3 if self.selected else 2)
        if self._status_id:
            self.canvas.delete(self._status_id)
            self._status_id = None

    # ------------------------------------------------------------------ #
    # TOOL ĐANG CHẠY — popup nhỏ nổi trên bubble, tự biến mất sau vài giây
    # ------------------------------------------------------------------ #
    def show_tool_running(self, tool_name: str, ttl_ms: int = 3000):
        # Hủy popup cũ (nếu có) trước khi hiện popup mới, tránh chồng chữ
        if self._tool_popup_after_id:
            self.canvas.after_cancel(self._tool_popup_after_id)
            self._tool_popup_after_id = None
        if self._tool_popup_id:
            self.canvas.delete(self._tool_popup_id)

        self._tool_popup_id = self.canvas.create_text(
            self.x, self.y - self.radius - 14, text=f"⚙️ {tool_name}",
            fill="#FFD166", font=("Helvetica", 8, "bold"),
            tags=("bubble", self.id),
        )

        def _clear():
            if self._tool_popup_id:
                self.canvas.delete(self._tool_popup_id)
                self._tool_popup_id = None
            self._tool_popup_after_id = None

        self._tool_popup_after_id = self.canvas.after(ttl_ms, _clear)