"""
=========================================================
 Agent Monitor
---------------------------------------------------------
 Quản lý toàn bộ Agent đang hoạt động trong hệ thống.

 Dashboard
        ▲
        │
 AgentMonitor
        ▲
        │
 EventBus

=========================================================
"""

from threading import Lock
from datetime import datetime

from core.monitoring.event_bus_1 import event_bus
from core.monitoring.models import (
    AgentInfo,
    AgentEvent,
)


class AgentMonitor:

    def __init__(self):

        self._agents = {}

        self._lock = Lock()

        self._subscribe_events()

    # =====================================================

    def _subscribe_events(self):

        event_bus.subscribe(
            "AGENT_CREATED",
            self._on_agent_created
        )

        event_bus.subscribe(
            "AGENT_STATUS",
            self._on_agent_status
        )

        event_bus.subscribe(
            "AGENT_FINISHED",
            self._on_agent_finished
        )

    # =====================================================

    def _on_agent_created(self, event):

        # Hỗ trợ 2 dạng payload:
        #  (1) agent_monitor.register_agent() publish với key "agent" = AgentInfo
        #  (2) agent_factory.py / crewai_bridge.py publish rời rạc
        #      agent_id / name / role (không có object AgentInfo dựng sẵn)
        if "agent" in event:
            agent: AgentInfo = event["agent"]
        else:
            agent = AgentInfo(
                agent_id = event.get("agent_id", "?"),
                name     = event.get("name", "Agent"),
                role     = event.get("role", "Unknown"),
                status   = "Created",
                start_time = datetime.now(),
            )

        with self._lock:

            self._agents[agent.agent_id] = agent

    # =====================================================

    def _on_agent_status(self, event):

        info: AgentEvent = event["event"]

        with self._lock:

            if info.agent_id not in self._agents:
                return

            agent = self._agents[info.agent_id]

            agent.status = info.status

            agent.current_task = info.task

    # =====================================================

    def _on_agent_finished(self, event):

        agent_id = event["agent_id"]

        with self._lock:

            if agent_id not in self._agents:
                return

            self._agents[agent_id].status = "Finished"

            self._agents[agent_id].end_time = datetime.now()

    # =====================================================

    def register_agent(
        self,
        agent_id,
        name,
        role
    ):

        agent = AgentInfo(

            agent_id=agent_id,

            name=name,

            role=role,

            status="Created",

            start_time=datetime.now()
        )

        event_bus.publish(

            "AGENT_CREATED",

            agent=agent

        )

        return agent

    # =====================================================

    def update_status(
        self,
        agent_id,
        status,
        task=""
    ):

        event = AgentEvent(

            event_type="STATUS",

            agent_id=agent_id,

            status=status,

            task=task

        )

        event_bus.publish(

            "AGENT_STATUS",

            event=event

        )

    # =====================================================

    def finish_agent(
        self,
        agent_id
    ):

        event_bus.publish(

            "AGENT_FINISHED",

            agent_id=agent_id

        )

    # =====================================================

    def get_agent(self, agent_id):

        with self._lock:

            return self._agents.get(agent_id)

    # =====================================================

    def get_all_agents(self):

        with self._lock:

            return list(self._agents.values())

    # =====================================================

    def remove_agent(
        self,
        agent_id
    ):

        with self._lock:

            if agent_id in self._agents:

                del self._agents[agent_id]

    # =====================================================

    def clear(self):

        with self._lock:

            self._agents.clear()


# =========================================================

agent_monitor = AgentMonitor()