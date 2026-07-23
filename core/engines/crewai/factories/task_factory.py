# core/engines/crewai/factories/task_factory.py
# ============================================================
#  TASK FACTORY v2 — Tự động lưu code ra file khi task xong
# ============================================================

import os
import random

try:
    from crewai import Task
    CREWAI_OK = True
except ImportError:
    CREWAI_OK = False

from core.monitoring.event_bus_1 import event_bus


class TaskFactory:

    @staticmethod
    def from_plan_item(task_data: dict, agent,
                       output_dir: str = "output",
                       on_done=None) -> "Task":
        task_id = task_data.get("task_id", "?")
        desc    = task_data.get("description", "")
        role    = task_data.get("target_role", "Agent")

        # Tên file output dựa trên role + task_id
        output_file = None
        if role.lower() in ("coder", "dev", "developer"):
            output_file = os.path.join(output_dir, f"task_{task_id}_output.py")

        def _callback(output):
            result_str = str(output)

            # ── Tự động trích code và lưu file ──────────────
            if role.lower() in ("coder", "dev", "developer"):
                TaskFactory._auto_save_code(
                    result_str, task_id, role, output_dir,
                    getattr(agent, "role", role)
                )

            event_bus.publish("TASK_DONE",
                task_id = task_id,
                role    = role,
                result  = result_str[:200],
            )
            if on_done:
                on_done(task_id, output)

        return Task(
            description     = desc,
            agent           = agent,
            expected_output = (
                f"Code Python hoàn chỉnh được lưu vào file trong thư mục '{output_dir}/'"
                if role.lower() == "coder"
                else f"Kết quả chi tiết cho task {task_id}: {desc[:60]}"
            ),
            output_file = output_file,  # CrewAI tự lưu vào file này
            callback    = _callback,
        )

    @staticmethod
    def _auto_save_code(text: str, task_id, role: str,
                        output_dir: str, agent_name: str):
        """
        Trích code block từ text → lưu file thật → publish FILE_CREATE
        """
        import re
        os.makedirs(output_dir, exist_ok=True)

        EXT_MAP = {
            "python": ".py", "py": ".py",
            "javascript": ".js", "js": ".js",
            "html": ".html", "css": ".css",
            "bash": ".sh",   "sql": ".sql",
            "json": ".json",
        }

        pattern = r"```(\w*)\n(.*?)```"
        matches = re.findall(pattern, text, re.DOTALL)

        if matches:
            for idx, (lang, code) in enumerate(matches):
                lang = lang.lower().strip() or "txt"
                ext  = EXT_MAP.get(lang, ".txt")
                filename = f"task_{task_id}_{idx+1}{ext}"
                filepath = os.path.join(output_dir, filename)
                os.makedirs(os.path.dirname(filepath), exist_ok=True)

                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(code.strip())

                event_bus.publish("FILE_CREATE",
                    filepath = filepath.replace("\\", "/"),
                    content  = code.strip(),
                    agent_id = agent_name,
                )
                print(f"✅ Đã lưu code: {filepath}")
        else:
            # Không có code block → lưu toàn bộ text làm .txt
            filename = f"task_{task_id}_result.txt"
            filepath = os.path.join(output_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(text)
            event_bus.publish("FILE_CREATE",
                filepath = filepath.replace("\\", "/"),
                content  = text,
                agent_id = agent_name,
            )

    @staticmethod
    def from_plan(plan: list, agent_map: dict,
                  output_dir: str = "output",
                  on_done=None) -> list:
        tasks = []
        for item in plan:
            role  = item.get("target_role", "")
            agent = agent_map.get(role)
            if not agent:
                continue
            task = TaskFactory.from_plan_item(
                item, agent, output_dir, on_done)
            tasks.append(task)
        return tasks