# core/engines/crewai/factories/agent_factory.py
# ============================================================
#  AGENT FACTORY v4 — Không tools, tập trung chạy ổn định
#  Code output tự động lưu file qua task_factory callback
# ============================================================

import os
import random

try:
    from crewai import Agent, LLM
    CREWAI_OK = True
except ImportError:
    CREWAI_OK = False

from core.engines.crewai.factories.llm_factory import LLMFactory
from core.monitoring.event_bus_1 import event_bus


class AgentFactory:

    def __init__(self, notifier=None, output_dir: str = "output"):
        self.notifier   = notifier
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def create_researcher(self) -> "Agent":
        return self._make(
            role      = "Researcher",
            goal      = (
                "Thu thập thông tin, nghiên cứu yêu cầu kỹ càng. "
                "Trả về báo cáo chi tiết bằng tiếng Việt. KHÔNG viết code."
            ),
            backstory = "Chuyên gia nghiên cứu với 10 năm kinh nghiệm tổng hợp thông tin.",
            provider  = "gemini",
        )

    def create_coder(self) -> "Agent":
        return self._make(
            role      = "Coder",
            goal      = (
                "Viết code/tài liệu hoàn chỉnh theo ĐÚNG loại file được yêu cầu "
                "(python, json, sql, yaml, markdown...). "
                "Bọc nội dung trong khối markdown ĐÚNG NGÔN NGỮ, ví dụ: "
                "```python ... ``` cho code Python, ```json ... ``` cho file JSON, "
                "```sql ... ``` cho schema SQL, ```yaml ... ``` cho cấu hình. "
                "KHÔNG được bọc JSON/SQL/YAML trong ```python```. "
                "Nếu file cần nằm trong thư mục con (vd core/schemas/manifest.json), "
                "ghi rõ đường dẫn đầy đủ ở dòng comment/khai báo đầu tiên. "
                "PHẢI có nội dung thật, KHÔNG giải thích suông."
            ),
            backstory = (
                "Lập trình viên/kiến trúc sư hệ thống senior 10 năm. "
                "Luôn dùng đúng tag ngôn ngữ trong khối markdown để hệ thống tự lưu "
                "đúng định dạng file (.py, .json, .sql, .yaml...)."
            ),
            provider  = "gemini",
        )

    def create_analyst(self) -> "Agent":
        return self._make(
            role      = "Analyst",
            goal      = "Phân tích dữ liệu, tìm xu hướng, đưa ra kết luận có cơ sở.",
            backstory = "Chuyên gia phân tích dữ liệu.",
            provider  = "gemini",
        )

    def create_tester(self) -> "Agent":
        return self._make(
            role      = "Tester",
            goal      = (
                "Viết test case Python trong khối ```python ... ```. "
                "Test phải chạy được ngay với pytest."
            ),
            backstory = "QA Engineer chuyên nghiệp.",
            provider  = "gemini",
        )

    def create_by_role(self, role: str) -> "Agent":
        r = role.lower()
        if any(k in r for k in ["research", "web", "search", "thu thập"]):
            return self.create_researcher()
        elif any(k in r for k in ["code", "coder", "dev", "lập trình"]):
            return self.create_coder()
        elif any(k in r for k in ["anal", "phân tích", "data"]):
            return self.create_analyst()
        elif any(k in r for k in ["test", "qa", "kiểm thử"]):
            return self.create_tester()
        else:
            return self.create_researcher()

    def _make(self, role, goal, backstory,
              provider="gemini", agent_id=None) -> "Agent":
        llm = LLMFactory.create_for_role(role)

        agent = Agent(
            role             = role,
            goal             = goal,
            backstory        = backstory,
            llm              = llm,
            tools            = [],           # Không tools → tránh lỗi tool calling
            verbose          = True,
            allow_delegation = False,
            # Tắt system prompt mới của CrewAI để tương thích Gemini
            use_system_prompt = False,
        )

        aid  = agent_id or f"A{random.randint(10,99)}"
        name = f"CrewAI-{role}"

        # Publish lên EventBus → TableView & ListView nhận
        event_bus.publish("AGENT_CREATED",
            agent_id = aid,
            name     = name,
            role     = role,
        )

        if self.notifier:
            self.notifier.on_agent_created(aid, name, role)

        return agent