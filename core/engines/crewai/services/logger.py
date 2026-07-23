# core/engines/crewai/services/logger.py
# ============================================================
#  CREW LOGGER — Ghi log CrewAI ra file + hiện lên UI
# ============================================================

import os
import time
from core.monitoring.event_bus_1 import event_bus


class CrewLogger:

    def __init__(self, log_dir: str = "logs"):
        self.log_dir  = log_dir
        self._session = time.strftime("%Y%m%d_%H%M%S")
        os.makedirs(log_dir, exist_ok=True)
        self._subscribe()

    def _subscribe(self):
        for evt in ["CREW_START","CREW_DONE","TASK_DONE",
                    "AGENT_CREATED","LLM_CREATED"]:
            event_bus.subscribe(evt, self._on_event)

    def _on_event(self, event: dict):
        name = event.get("event", "UNKNOWN")
        ts   = time.strftime("%H:%M:%S")
        line = f"[{ts}] {name} | {self._fmt(event)}\n"
        self._write(line)

    def _fmt(self, event: dict) -> str:
        skip = {"event", "timestamp"}
        parts = [f"{k}={v}" for k, v in event.items() if k not in skip]
        return " | ".join(parts)[:200]

    def _write(self, line: str):
        path = os.path.join(self.log_dir, f"crew_{self._session}.log")
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass

    def log(self, message: str):
        """Ghi thủ công"""
        self._write(f"[{time.strftime('%H:%M:%S')}] MANUAL | {message}\n")
