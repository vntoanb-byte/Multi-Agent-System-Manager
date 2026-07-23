# agents/workers/web_chat_agent.py
import threading
import queue
import time

class WebChatAgent(threading.Thread):
    def __init__(self, agent_id: str, name: str, role: str, task_queue: queue.Queue, orchestrator):
        super().__init__()
        self.agent_id = agent_id
        self.name = name
        self.role = role
        self.task_queue = task_queue
        self.orchestrator = orchestrator
        self.running = True
        self.daemon = True

    def run(self):
        while self.running:
            try:
                task = self.task_queue.get(timeout=1)
                
                if task.get("target_role") == self.role:
                    self.orchestrator.update_agent_status_to_ui(self.agent_id, "🟡 Đang xử lý API...")
                    self.orchestrator.log_to_ui(f"🌐 [{self.name}] Đang làm Task {task['task_id']}: {task['description']}")
                    
                    # Giả lập thời gian cào API/Web chat mất 3 giây
                    time.sleep(3)
                    
                    self.orchestrator.log_to_ui(f"✅ [{self.name}] Đã hoàn thành Task {task['task_id']}!")
                    self.task_queue.task_done()
                    self.orchestrator.update_agent_status_to_ui(self.agent_id, "🟢 Đang đợi lệnh...")
                else:
                    self.task_queue.put(task)
                    time.sleep(0.5)
            except queue.Empty:
                continue