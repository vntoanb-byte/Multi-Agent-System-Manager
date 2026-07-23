# core/engines/crewai/callbacks.py
# ============================================================
#  CREWAI CALLBACKS — Bắt events từ CrewAI và publish lên EventBus
#  Đây là cầu nối QUAN TRỌNG để lấy token, task status từ CrewAI
# ============================================================

from core.monitoring.event_bus_1 import event_bus


class CrewCallbackHandler:
    """
    Callback handler truyền vào CrewAI để bắt mọi sự kiện:
    - LLM call bắt đầu/kết thúc → lấy token count
    - Task bắt đầu/kết thúc
    - Tool được gọi
    - Agent suy nghĩ (chain of thought)
    """

    def __init__(self, agent_id: str = "", agent_name: str = ""):
        self.agent_id   = agent_id
        self.agent_name = agent_name

    # ── LLM Callbacks ────────────────────────────────────────
    def on_llm_start(self, serialized, prompts, **kwargs):
        """Gọi khi LLM bắt đầu nhận prompt"""
        model = serialized.get("name", "") if serialized else ""
        event_bus.publish("AGENT_THINK",
            agent_id = self.agent_id,
            thought  = f"Đang gửi prompt lên LLM ({model})..."
        )

    def on_llm_end(self, response, **kwargs):
        """Gọi khi LLM trả về response — LẤY TOKEN Ở ĐÂY"""
        tokens = 0
        try:
            # CrewAI/LangChain lưu token trong llm_output
            if hasattr(response, "llm_output") and response.llm_output:
                usage = response.llm_output.get("token_usage", {})
                tokens = usage.get("total_tokens", 0)
            # Fallback: đếm từ generations
            if not tokens and hasattr(response, "generations"):
                for gens in response.generations:
                    for gen in gens:
                        if hasattr(gen, "generation_info") and gen.generation_info:
                            tokens += gen.generation_info.get("token_count", 0)
        except Exception:
            pass

        event_bus.publish("LLM_CALL",
            agent_id = self.agent_id,
            tokens   = tokens,
            model    = "",
        )

    def on_llm_error(self, error, **kwargs):
        event_bus.publish("AGENT_ERROR",
            agent_id = self.agent_id,
            error    = str(error)[:200]
        )

    # ── Tool Callbacks ────────────────────────────────────────
    def on_tool_start(self, serialized, input_str, **kwargs):
        tool_name = serialized.get("name", "tool") if serialized else "tool"
        event_bus.publish("TOOL_CALL",
            agent_id  = self.agent_id,
            tool_name = tool_name,
            args      = str(input_str)[:100]
        )
        event_bus.publish("AGENT_STATUS",
            event = _make_event(self.agent_id,
                                f"🔧 Đang dùng tool: {tool_name}", "running")
        )

    def on_tool_end(self, output, **kwargs):
        event_bus.publish("AGENT_THINK",
            agent_id = self.agent_id,
            thought  = f"Tool trả về: {str(output)[:120]}"
        )

    def on_tool_error(self, error, **kwargs):
        event_bus.publish("AGENT_ERROR",
            agent_id = self.agent_id,
            error    = f"Tool lỗi: {str(error)[:120]}"
        )

    # ── Agent Callbacks ───────────────────────────────────────
    def on_agent_action(self, action, **kwargs):
        """Gọi khi agent quyết định làm gì đó"""
        thought = str(action.log)[:200] if hasattr(action, "log") else ""
        if thought:
            event_bus.publish("AGENT_THINK",
                agent_id = self.agent_id,
                thought  = thought
            )

    def on_agent_finish(self, finish, **kwargs):
        """Gọi khi agent hoàn thành"""
        event_bus.publish("AGENT_FINISHED",
            agent_id = self.agent_id
        )

    # ── Chain Callbacks ───────────────────────────────────────
    def on_chain_start(self, serialized, inputs, **kwargs):
        pass

    def on_chain_end(self, outputs, **kwargs):
        pass

    def on_chain_error(self, error, **kwargs):
        event_bus.publish("AGENT_ERROR",
            agent_id = self.agent_id,
            error    = str(error)[:200]
        )


# ── Helper ────────────────────────────────────────────────────
class _AgentEventShim:
    """Shim để tạo AgentEvent nhanh mà không import models"""
    def __init__(self, agent_id, status, task=""):
        self.agent_id = agent_id
        self.status   = status
        self.task     = task

def _make_event(agent_id, status, task=""):
    return _AgentEventShim(agent_id, status, task)
