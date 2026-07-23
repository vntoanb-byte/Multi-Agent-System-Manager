"""
tab/member/agent_registry.py
============================================================
Bảng cấu hình LLM THỦ CÔNG cho từng VAI TRÒ nhân sự AI trên sơ đồ
(director = Giám đốc AI, manager = Quản lý AI, employee, researcher, coder).

Đây là nơi DUY NHẤT quyết định "ai chỉ huy bằng GPT, ai chạy bằng Gemini,
ai chạy bằng Claude" — tách hẳn khỏi:
  - member_bridge.py   (chỉ lo build Agent CrewAI thật)
  - llm_factory.py      (chỉ lo tạo instance LLM thật nếu project có sẵn)
để người dùng chỉnh sửa qua UI (xem agent_registry_dialog.py) mà không
phải đụng vào code logic.

Cấu hình được lưu xuống config/agent_llm_config.json, tự nạp lại mỗi khi
mở app. Nếu file chưa tồn tại, dùng DEFAULT_REGISTRY bên dưới.

LƯU Ý: file JSON này chỉ lưu TÊN provider/model, KHÔNG lưu API key. API
key vẫn phải cấu hình qua biến môi trường / .env như dự án đang làm.
"""
from __future__ import annotations

import json
import os

CONFIG_PATH = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "..", "..", "config", "agent_llm_config.json")
)

PROVIDERS = ["openai", "gemini", "anthropic", "groq"]

PROVIDER_LABELS = {
    "openai":    "OpenAI (GPT)",
    "gemini":    "Google (Gemini)",
    "anthropic": "Anthropic (Claude)",
    "groq":      "Groq",
}

# Model gợi ý theo provider — hiện trong Combobox của agent_registry_dialog.py
# (người dùng vẫn có thể tự gõ model khác không có trong danh sách).
SUGGESTED_MODELS = {
    "openai":    ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"],
    "gemini":    ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-1.5-pro"],
    "anthropic": ["claude-opus-4-1", "claude-sonnet-4-5", "claude-3-5-haiku-20241022"],
    "groq":      ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"],
}

# Mặc định: mỗi ROLE bubble (khớp với theme.ROLE_ORDER) do 1 provider chỉ huy.
# "director" = Giám đốc AI / CEO ảo, đứng đầu sơ đồ -> mặc định model mạnh nhất.
DEFAULT_REGISTRY = {
    "director":   {"provider": "openai", "model": "gpt-4o",           "temperature": 0.4},
    "manager":    {"provider": "gemini", "model": "gemini-2.5-pro",   "temperature": 0.5},
    "employee":   {"provider": "openai", "model": "gpt-4o-mini",      "temperature": 0.7},
    "researcher": {"provider": "gemini", "model": "gemini-2.5-flash", "temperature": 0.6},
    "coder":      {"provider": "openai", "model": "gpt-4o-mini",      "temperature": 0.3},
}


class AgentRegistry:
    """Singleton nhỏ giữ cấu hình LLM theo role, đọc/ghi ra JSON."""

    def __init__(self, path: str = CONFIG_PATH):
        self.path = path
        self._data: dict = {}
        self.load()

    def load(self):
        loaded = {}
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
            except Exception as exc:
                print(f"[AgentRegistry] Cảnh báo: không đọc được {self.path}: {exc}")
                loaded = {}

        # merge: bắt đầu từ default, ghi đè bằng những gì đã lưu -> luôn có
        # đủ 5 role kể cả khi file cũ thiếu role mới thêm sau này.
        merged = {role: cfg.copy() for role, cfg in DEFAULT_REGISTRY.items()}
        for role, cfg in loaded.items():
            merged.setdefault(role, {}).update(cfg)
        self._data = merged

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def get(self, role: str) -> dict:
        return self._data.get(role, DEFAULT_REGISTRY.get(role, DEFAULT_REGISTRY["employee"])).copy()

    def set(self, role: str, provider: str, model: str, temperature: float = None):
        cfg = self._data.setdefault(role, {})
        cfg["provider"] = provider
        cfg["model"] = model
        if temperature is not None:
            cfg["temperature"] = temperature
        self.save()

    def all_roles(self):
        return list(self._data.keys())

    # ------------------------------------------------------------------ #
    # Dùng trực tiếp trong member_bridge.py khi build Agent CrewAI thật
    # ------------------------------------------------------------------ #
    def build_llm(self, role: str, agent_id: str = ""):
        """Tạo instance crewai.LLM theo đúng cấu hình đã set cho role.
        Trả về None nếu chưa cài crewai (member_bridge.py sẽ tự fallback)."""
        cfg = self.get(role)
        provider = cfg.get("provider", "openai")
        model = cfg.get("model", "gpt-4o-mini")
        temperature = cfg.get("temperature", 0.7)

        # CrewAI (dùng LiteLLM bên dưới) cần prefix provider cho model không
        # phải OpenAI, dạng "gemini/model-name", "anthropic/model-name"...
        prefix_map = {"gemini": "gemini/", "anthropic": "anthropic/", "groq": "groq/"}
        prefix = prefix_map.get(provider, "")
        model_str = model if (not prefix or model.startswith(prefix)) else f"{prefix}{model}"

        try:
            from crewai import LLM
            return LLM(model=model_str, temperature=temperature)
        except ImportError:
            return None


# Instance dùng chung toàn app — import cái này ở nơi khác (member_bridge.py,
# team_bridge.py...), ĐỪNG tự tạo AgentRegistry() mới ở chỗ khác kẻo lệch
# trạng thái đã lưu/chưa lưu.
agent_registry = AgentRegistry()