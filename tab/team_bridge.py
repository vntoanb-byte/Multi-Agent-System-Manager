"""
tab/team_bridge.py
============================================================
Cầu nối bằng FILE JSON giữa DASHBOARD (nơi ManagerAgent lập kế hoạch từ
1 "big goal") và MEMBER (nơi sơ đồ bong bóng tổ chức đội ngũ thật để
Triển khai CrewAI).

LUỒNG HOẠT ĐỘNG:
  1. Người dùng nhập goal ở Dashboard -> bấm "📋 LẬP KẾ HOẠCH"
     -> orchestrator gọi ManagerAgent.make_plan(goal)
     -> agents/manager_agent.py sau khi có plan hợp lệ, gọi
        save_plan_as_chart(plan, goal) NGAY TRONG FILE NÀY
     -> tự sinh sơ đồ 3 tầng (Giám đốc AI -> Quản lý AI -> từng
        Researcher/Coder) và ghi ra TEAM_CHART_FILE (JSON, đúng schema
        NodeManager.export_chart() để nạp lại bằng import_chart() có sẵn).

  2. Người dùng có thể SỬA lại plan ở bảng review bên Dashboard rồi bấm
     nút "📤 Gửi đội ngũ sang Member" (đã thêm trong dashboard_view.py)
     -> gọi lại save_plan_as_chart() với plan đã chỉnh sửa, ghi đè file.

  3. Bên tab Member, người dùng bấm nút "📥 Nạp kế hoạch từ Dashboard"
     (cần thêm vào member_view.py, gọi NodeManager.load_plan_from_dashboard())
     -> đọc lại đúng TEAM_CHART_FILE -> vẽ sơ đồ ra canvas.

  4. Người dùng review/sửa sơ đồ (đổi tên, thêm bớt người, gán tool...)
     như bình thường rồi bấm "🚀 Triển khai Đội ngũ"
     (NodeManager.deploy_team(), đã có sẵn) để tạo Agent CrewAI thật,
     dùng đúng LLM đã cấu hình trong agent_registry.py cho từng vai trò.

File JSON KHÔNG lưu API key hay bất kỳ thông tin nhạy cảm nào — chỉ có
tên, vai trò, vị trí, tool, TÊN model LLM (không phải key) và
system_prompt lấy từ mô tả task. API key vẫn lấy từ biến môi trường/.env
như dự án đang làm (xem llm_factory.py / agent_registry.py).
"""
from __future__ import annotations

import json
import os
import time

from tab.member import theme
from tab.member.agent_registry import agent_registry

# -- Vị trí file JSON dùng chung giữa Dashboard và Member --
# Giả định layout project: <root>/tab/team_bridge.py, <root>/agents/manager_agent.py
# => project root là thư mục cha của tab/. Nếu project của bạn có cấu trúc
# khác, chỉnh lại PROJECT_ROOT hoặc set biến môi trường TEAM_CHART_FILE.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
TEAM_CHART_FILE = os.environ.get(
    "TEAM_CHART_FILE", os.path.join(DATA_DIR, "team_chart_from_dashboard.json")
)

# Map role THẬT do ManagerAgent sinh ra ("Researcher"/"Coder", xem
# agents/manager_agent.py) -> role bubble hiển thị trên sơ đồ Member
# (ngược với theme.REAL_ROLE_MAP, vốn đi từ bubble -> role thật).
TASK_ROLE_TO_BUBBLE = {
    "Researcher": "researcher",
    "Coder": "coder",
}


def plan_to_chart(plan: list, goal: str = "") -> dict:
    """
    Chuyển plan phẳng (list task do ManagerAgent sinh ra, mỗi task có
    target_role/description/filename) thành 1 sơ đồ tổ chức 3 tầng:

        Giám đốc AI (director, đứng đầu sơ đồ)
          └── Quản lý AI (manager)
                ├── task 1 (researcher / coder ...)
                ├── task 2
                └── ...

    Model LLM của từng node lấy từ agent_registry.py (cấu hình thủ công
    theo role) — KHÔNG hardcode ở đây, để đổi cấu hình AI chỉ cần sửa 1
    chỗ duy nhất.
    """
    nodes = []
    connections = []

    def _add_node(node_id, name, role, parent_id, x, y, system_prompt=""):
        cfg = agent_registry.get(role)
        nodes.append({
            "id": node_id,
            "name": name,
            "role": role,
            "tools": [],
            "x": x, "y": y,
            "parent_id": parent_id,
            "llm_model": cfg.get("model", "gpt-4o-mini"),
            "temperature": cfg.get("temperature", 0.7),
            "system_prompt": system_prompt,
        })

    center_x = 520

    director_id = "dashboard_director"
    _add_node(director_id, "Giám đốc AI", "director", None,
              center_x, theme.TREE_TOP_MARGIN,
              system_prompt=f"Chịu trách nhiệm cao nhất cho mục tiêu: {goal}".strip())

    manager_id = "dashboard_manager"
    _add_node(manager_id, "Quản lý AI (Manager)", "manager", director_id,
              center_x, theme.TREE_TOP_MARGIN + theme.TREE_LEVEL_GAP_Y,
              system_prompt="Phân rã mục tiêu thành task cụ thể và điều phối "
                             "đội ngũ Researcher/Coder bên dưới.")
    connections.append([director_id, manager_id])

    tasks = [t for t in plan if t.get("target_role") in TASK_ROLE_TO_BUBBLE]
    n = max(len(tasks), 1)
    spacing = min(190, max(120, 900 / n))
    start_x = center_x - spacing * (n - 1) / 2
    y = theme.TREE_TOP_MARGIN + 2 * theme.TREE_LEVEL_GAP_Y

    for i, task in enumerate(tasks):
        bubble_role = TASK_ROLE_TO_BUBBLE.get(task.get("target_role"), "employee")
        tid = task.get("task_id", i + 1)
        fname = task.get("filename", "")
        label = f"{task.get('target_role')} #{tid}" + (f" ({fname})" if fname else "")
        node_id = f"dashboard_task_{tid}"
        _add_node(node_id, label, bubble_role, manager_id,
                  start_x + i * spacing, y,
                  system_prompt=task.get("description", ""))
        connections.append([manager_id, node_id])

    return {
        "nodes": nodes,
        "connections": connections,
        "meta": {
            "source": "dashboard",
            "goal": goal,
            "created_at": time.time(),
        },
    }


def save_plan_as_chart(plan: list, goal: str = "", filepath: str = None) -> str:
    """Sinh sơ đồ từ plan rồi ghi ra JSON. Gọi từ agents/manager_agent.py
    ngay sau khi có plan hợp lệ, và/hoặc từ dashboard_view.py khi người
    dùng bấm '📤 Gửi đội ngũ sang Member' với plan đã chỉnh sửa."""
    filepath = filepath or TEAM_CHART_FILE
    chart = plan_to_chart(plan, goal)
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(chart, f, ensure_ascii=False, indent=2)
    return filepath


def has_pending_plan(filepath: str = None) -> bool:
    return os.path.exists(filepath or TEAM_CHART_FILE)


def load_chart(filepath: str = None) -> dict:
    filepath = filepath or TEAM_CHART_FILE
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)