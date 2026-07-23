# core/engines/crewai/utils/role_mapper.py
# ============================================================
#  ROLE MAPPER — Ánh xạ role string → agent type
#  Thay thế if/else rải rác khắp nơi bằng 1 chỗ duy nhất
# ============================================================

ROLE_MAP = {
    # Researcher variants
    "researcher":  "researcher",
    "research":    "researcher",
    "web":         "researcher",
    "search":      "researcher",
    "cào":         "researcher",
    "thu thập":    "researcher",
    "crawler":     "researcher",

    # Coder variants
    "coder":       "coder",
    "code":        "coder",
    "dev":         "coder",
    "developer":   "coder",
    "lập trình":   "coder",
    "script":      "coder",
    "programmer":  "coder",

    # Analyst variants
    "analyst":     "analyst",
    "anal":        "analyst",
    "phân tích":   "analyst",
    "data":        "analyst",
    "insight":     "analyst",

    # Tester variants
    "tester":      "tester",
    "test":        "tester",
    "qa":          "tester",
    "kiểm thử":    "tester",

    # Manager variants
    "manager":     "manager",
    "quản lý":     "manager",
    "lead":        "manager",
    "planner":     "manager",
}


class RoleMapper:

    @staticmethod
    def normalize(role: str) -> str:
        """
        Chuẩn hóa role string về dạng chuẩn.
        VD: "Senior Researcher" → "researcher"
        """
        role_lower = role.lower().strip()

        # Tìm keyword khớp
        for keyword, canonical in ROLE_MAP.items():
            if keyword in role_lower:
                return canonical

        # Không khớp gì → researcher mặc định
        return "researcher"

    @staticmethod
    def get_display_name(role: str) -> str:
        """Trả về tên hiển thị đẹp"""
        canonical = RoleMapper.normalize(role)
        display = {
            "researcher": "🔍 Researcher",
            "coder":      "💻 Coder",
            "analyst":    "📊 Analyst",
            "tester":     "🧪 Tester",
            "manager":    "🧠 Manager",
        }
        return display.get(canonical, f"🤖 {role}")

    @staticmethod
    def get_color(role: str) -> str:
        """Trả về màu hex cho role — dùng trong UI"""
        canonical = RoleMapper.normalize(role)
        colors = {
            "researcher": "#4a90e2",
            "coder":      "#27ae60",
            "analyst":    "#e67e22",
            "tester":     "#8e44ad",
            "manager":    "#c0392b",
        }
        return colors.get(canonical, "#4a90e2")

    @staticmethod
    def all_roles() -> list:
        """Trả về list tất cả role chuẩn"""
        return ["manager", "researcher", "coder", "analyst", "tester"]
