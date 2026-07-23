# core/engines/crewai/factories/llm_factory.py
# ============================================================
#  LLM FACTORY v5 — Đơn giản, ổn định với CrewAI 1.14.7
#
#  Vấn đề CallTrackedLLM: CrewAI 1.14.7 gọi LLM qua LiteLLM
#  nội bộ, không qua Python method → __getattr__ không bắt được.
#
#  Giải pháp: Dùng CrewAI step_callback để bắt mỗi bước agent
#  → publish LLM_CALL từ runner thay vì từ LLM wrapper.
# ============================================================

import os
import time

try:
    from crewai import LLM
    CREWAI_OK = True
except ImportError:
    CREWAI_OK = False

from core.monitoring.event_bus_1 import event_bus


class LLMFactory:

    PROVIDER_PRIORITY = ["groq", "gemini", "openrouter"]

    MODEL_MAP = {
        "groq":       "groq/llama-3.3-70b-versatile",
        "gemini":     "gemini/gemini-2.5-flash",
        "openrouter": "openrouter/meta-llama/llama-3.1-8b-instruct:free",
    }

    KEY_MAP = {
        "groq":       "GROQ_API_KEY",
        "gemini":     "GEMINI_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }

    @staticmethod
    def create(provider: str = "groq", agent_id: str = "") -> "LLM":
        if not CREWAI_OK:
            raise ImportError("CrewAI chưa được cài đặt")

        order = [provider] + [
            p for p in LLMFactory.PROVIDER_PRIORITY if p != provider
        ]

        for p in order:
            key = os.getenv(LLMFactory.KEY_MAP.get(p, ""), "")
            if not key:
                continue
            model = LLMFactory.MODEL_MAP.get(p)
            if not model:
                continue
            try:
                llm = LLM(
                    model       = model,
                    api_key     = key,
                    temperature = 0.1,
                    max_tokens  = 8192,
                    # ── Callbacks của LiteLLM ─────────────────
                    # CrewAI truyền callbacks này xuống LiteLLM
                    callbacks   = [_make_litellm_callback(p, model, agent_id)],
                )
                event_bus.publish("LLM_CREATED", provider=p, model=model)
                print(f"✅ LLM: [{p}] {model}")
                return llm

            except TypeError:
                # Nếu LLM không nhận callbacks param → tạo không có callbacks
                try:
                    llm = LLM(
                        model       = model,
                        api_key     = key,
                        temperature = 0.1,
                        max_tokens  = 8192,
                    )
                    event_bus.publish("LLM_CREATED", provider=p, model=model)
                    print(f"✅ LLM: [{p}] {model} (no callback)")
                    return llm
                except Exception as e2:
                    print(f"⚠️ {p} lỗi: {e2}")
                    continue

            except Exception as e:
                print(f"⚠️ {p} lỗi: {e} — thử provider khác...")
                continue

        raise ValueError(
            "❌ Không tạo được LLM!\n"
            "Kiểm tra GROQ_API_KEY hoặc GEMINI_API_KEY trong .env"
        )

    @staticmethod
    def create_for_role(role: str, agent_id: str = "") -> "LLM":
        r = role.lower()
        # Groq nhanh hơn cho code, Gemini tốt hơn cho phân tích
        if any(k in r for k in ["coder", "dev", "tester"]):
            provider = "groq" if os.getenv("GROQ_API_KEY") else "gemini"
        else:
            provider = "gemini" if os.getenv("GEMINI_API_KEY") else "groq"
        return LLMFactory.create(provider, agent_id=agent_id)

    @staticmethod
    def available_providers() -> list:
        return [
            p for p, env_key in LLMFactory.KEY_MAP.items()
            if os.getenv(env_key, "")
        ]

    @staticmethod
    def diagnose() -> str:
        lines = ["🔍 LLM DIAGNOSE:"]
        for p, env_key in LLMFactory.KEY_MAP.items():
            key = os.getenv(env_key, "")
            status = f"✅ có key ({key[:8]}...)" if key else "❌ không có key"
            lines.append(f"  {p}: {status}")
        providers = LLMFactory.available_providers()
        if not providers:
            lines.append("\n❌ KHÔNG CÓ PROVIDER NÀO!")
        else:
            lines.append(f"\n✅ Sẵn sàng: {providers}")
        return "\n".join(lines)


# ── LiteLLM callback ─────────────────────────────────────────
def _make_litellm_callback(provider: str, model: str, agent_id: str):
    """
    Tạo callback object cho LiteLLM.
    LiteLLM gọi success_handler sau mỗi lần LLM trả về.
    """
    class _CB:
        def __init__(self):
            self.provider = provider
            self.model    = model
            self.agent_id = agent_id

        def success_handler(self, kwargs, response_obj,
                            start_time, end_time):
            """Gọi khi LLM trả về thành công"""
            tokens = 0
            try:
                usage = getattr(response_obj, "usage", None)
                if usage:
                    tokens = getattr(usage, "total_tokens", 0) or 0
            except Exception:
                pass

            event_bus.publish("LLM_CALL",
                agent_id = self.agent_id,
                provider = self.provider,
                model    = self.model,
                tokens   = int(tokens),
                elapsed  = round((end_time - start_time).total_seconds(), 2)
                           if hasattr(end_time, "total_seconds") else 0,
            )

        def log_failure_event(self, kwargs, response_obj,
                              start_time, end_time):
            """Gọi khi LLM lỗi"""
            event_bus.publish("AGENT_ERROR",
                agent_id = self.agent_id,
                error    = str(response_obj)[:100],
            )

    return _CB()