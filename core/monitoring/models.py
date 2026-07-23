# core/monitoring/models.py
# ============================================================
#  DATA MODELS — Cấu trúc dữ liệu cho monitoring
# ============================================================

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class AgentInfo:
    """Thông tin đầy đủ của 1 Agent đang chạy"""
    agent_id:     str
    name:         str
    role:         str
    status:       str          = "Created"
    current_task: str          = ""
    tasks_done:   int          = 0
    start_time:   datetime     = field(default_factory=datetime.now)
    end_time:     Optional[datetime] = None
    llm_provider: str          = "gemini"

    @property
    def elapsed_seconds(self) -> int:
        end = self.end_time or datetime.now()
        return int((end - self.start_time).total_seconds())

    @property
    def is_active(self) -> bool:
        return self.status not in ("Finished", "Error", "Stopped")


@dataclass
class AgentEvent:
    """Sự kiện trạng thái của 1 Agent"""
    event_type: str
    agent_id:   str
    status:     str  = ""
    task:       str  = ""
    result:     str  = ""


@dataclass
class TaskRecord:
    """Ghi nhận 1 task đã chạy"""
    task_id:    int
    role:       str
    description: str
    status:     str          = "pending"
    result:     str          = ""
    start_time: datetime     = field(default_factory=datetime.now)
    end_time:   Optional[datetime] = None
