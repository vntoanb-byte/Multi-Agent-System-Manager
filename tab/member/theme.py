"""
Bảng màu & hằng số hiển thị dùng riêng cho màn hình Member (sơ đồ tổ chức
dạng bong bóng). Cố gắng lấy theo theme chung của app (tab.config); nếu
thiếu key nào thì dùng màu dự phòng để không làm crash toàn bộ app.
"""

try:
    from tab.config import (
        BG_DARK, BG_TOPBAR, ACCENT_BLUE, ACCENT_GRN, TEXT_PRI, TEXT_SEC, BG_BTN,
    )
except Exception:
    BG_DARK = "#1e1f29"
    BG_TOPBAR = "#15161e"
    ACCENT_BLUE = "#4aa3ff"
    ACCENT_GRN = "#3ddc97"
    TEXT_PRI = "#f5f6fa"
    TEXT_SEC = "#9aa0ac"
    BG_BTN = "#2a2c3a"

# Nền canvas / sidebar
CANVAS_BG = BG_DARK
SIDEBAR_BG = BG_TOPBAR
PANEL_BG = "#242634"
BORDER = "#3a3d4d"
SELECT_BORDER = "#ffd166"

# Màu theo vai trò (role) của bong bóng
ROLE_COLORS = {
    "director": "#FF6B6B",   # đỏ - Giám đốc
    "manager":  "#4AA3FF",   # xanh dương - Quản lý
    "employee": "#3DDC97",   # xanh lá - Nhân viên
    # -- 2 role THẬT mà agents/manager_agent.py hardcode, dùng để CrewAI
    # thật (engine) thực sự chạy được — khác với 3 role tổ chức ở trên,
    # vốn chỉ có ý nghĩa hiển thị sơ đồ chứ CrewAI không biết tới.
    "researcher": "#9B7EDE",  # tím - Researcher (role thật)
    "coder":      "#FFB86B",  # cam - Coder (role thật)
}
ROLE_LABELS = {
    "director": "Giám đốc",
    "manager": "Quản lý",
    "employee": "Nhân viên",
    "researcher": "Researcher",
    "coder": "Coder",
}
ROLE_ICONS = {
    "director": "🧑‍💼",
    "manager": "🧑‍💻",
    "employee": "👤",
    "researcher": "🔬",
    "coder": "👨‍💻",
}
ROLE_RADIUS = {
    "director": 46,
    "manager": 40,
    "employee": 34,
    "researcher": 36,
    "coder": 36,
}
ROLE_ORDER = ["director", "manager", "employee", "researcher", "coder"]

# Map role bubble (nội bộ, tiếng Việt/tổ chức) -> role THẬT mà
# agents/manager_agent.py + engine CrewAI hiểu ("Researcher"/"Coder").
# Đây là ĐIỂM MẤU CHỐT để member_bridge.py biết bubble nào nên nhận
# live status khi CrewAI thật chạy. director/manager/employee KHÔNG map
# sang role thật nào (trả về None) — vì đó là role tổ chức, không phải
# role thực thi CrewAI hiểu.
REAL_ROLE_MAP = {
    "researcher": "Researcher",
    "coder": "Coder",
}


def map_role_to_real(bubble_role: str) -> str | None:
    """Trả về role THẬT ('Researcher'/'Coder') tương ứng với role bubble,
    hoặc None nếu bubble đó chỉ mang tính tổ chức (director/manager/employee),
    không map được sang role CrewAI hiểu."""
    return REAL_ROLE_MAP.get(bubble_role)

# Màu đường kết nối
CONN_REPORT_COLOR = TEXT_PRI    # báo cáo trực tiếp (đường liền, có mũi tên)
CONN_LINK_COLOR = ACCENT_GRN    # phối hợp / hỗ trợ (đường đứt nét)

# Màu viền/nhãn theo trạng thái LIVE khi CrewAI thật đang chạy (qua EventBus)
STATUS_COLORS = {
    "waiting": "#3DDC97",   # xanh lá — đang đợi tới lượt
    "running": "#FFD166",   # vàng — đang xử lý
    "done":    "#4AA3FF",   # xanh dương — đã hoàn thành
    "error":   "#FF6B6B",   # đỏ — lỗi
}
CONN_PULSE_COLOR = "#FFD166"   # màu đường nối khi "sáng lên" lúc giao task

FONT_TITLE = ("Helvetica", 16, "bold")
FONT_NODE_NAME = ("Helvetica", 9, "bold")
FONT_NODE_ROLE = ("Helvetica", 8)
FONT_SIDEBAR_CAT = ("Helvetica", 10, "bold")
FONT_SIDEBAR_ITEM = ("Helvetica", 9)

# -- Auto-Layout & Zoom/Pan (canvas sơ đồ) --
GRID_SIZE = 40          # kích thước lưới ẩn — bong bóng "hít" vào khi kéo thả
ZOOM_MIN = 0.4           # thu nhỏ tối đa 40%
ZOOM_MAX = 2.5           # phóng to tối đa 250%
ZOOM_STEP = 1.1          # hệ số zoom mỗi nấc Ctrl + lăn chuột
TREE_LEVEL_GAP_Y = 150   # khoảng cách dọc giữa các cấp khi "Tự sắp xếp"
TREE_TOP_MARGIN = 90     # lề trên cùng khi "Tự sắp xếp"