# core/engines/crewai/services/runner.py
# ============================================================
#  CREW RUNNER v6 — Dùng filename từ plan thay vì task_X_Y
# ============================================================

import os
import re
import sys

try:
    from crewai import Crew, Process, Task
    CREWAI_OK = True
except ImportError:
    CREWAI_OK = False

from core.engines.crewai.factories.agent_factory import AgentFactory
from core.engines.crewai.factories.llm_factory   import LLMFactory
from core.monitoring.event_bus_1                   import event_bus

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.dirname(
             os.path.dirname(os.path.abspath(__file__)))))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

EXT_MAP = {
    "python": "py", "py": "py",
    "javascript": "js", "js": "js",
    "typescript": "ts", "ts": "ts",
    "html": "html", "css": "css",
    "bash": "sh", "shell": "sh",
    "sql": "sql", "json": "json",
}


def _safe_filename(fname: str, fallback: str = "output.txt") -> str:
    """
    Chặn path traversal (../, đường dẫn tuyệt đối, ổ đĩa Windows...).
    Vẫn cho phép thư mục con hợp lệ (vd core/schemas/x.json) nhưng
    luôn giữ kết quả nằm bên trong OUTPUT_DIR.
    """
    if not fname:
        return fallback
    # Chuẩn hoá dấu phân cách, bỏ ký tự ổ đĩa kiểu Windows (C:\...)
    fname = fname.replace("\\", "/")
    fname = re.sub(r'^[A-Za-z]:', '', fname)
    # Ghép với OUTPUT_DIR rồi resolve tuyệt đối, so sánh có còn nằm
    # trong OUTPUT_DIR không — chống mọi kiểu ../ hoặc /abs/path
    candidate = os.path.normpath(os.path.join(OUTPUT_DIR, fname))
    out_real  = os.path.normpath(OUTPUT_DIR)
    if candidate != out_real and not candidate.startswith(out_real + os.sep):
        return fallback
    return os.path.relpath(candidate, out_real)


class _StopCrewRequested(Exception):
    """Raised nội bộ để cắt Process.sequential khi người dùng bấm DỪNG
    giữa lúc crew đang chạy. Không phải lỗi thật, được bắt riêng trong
    CrewRunner.run()."""
    pass


class CrewRunner:

    def __init__(self, notifier=None, stop_flag=None):
        self.notifier       = notifier
        self.stop_flag      = stop_flag
        self._agent_factory = AgentFactory(
            notifier=notifier, output_dir=OUTPUT_DIR)
        self._active_crew = None
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        self._log(f"📁 Output: {OUTPUT_DIR}")

    # ----------------------------------------------------------
    def run(self, big_goal: str, task_plan: list) -> str:
        if not CREWAI_OK:
            raise ImportError("CrewAI chưa được cài đặt")

        self._log(f"🚀 Bắt đầu {len(task_plan)} task...")

        # ── Tạo agents ────────────────────────────────────────
        # Role KHÔNG phải coder (Researcher/Manager/Analyst...) dùng
        # CHUNG 1 Agent cho toàn bộ role đó (thường chỉ có 1-2 task/role,
        # không cần tách riêng).
        # Role LÀ coder/dev/tester: mỗi TASK tạo 1 Agent RIÊNG BIỆT — để
        # mỗi file/module có 1 "danh tính" độc lập trên Dashboard, dễ
        # thấy ngay task nào/agent nào lỗi thay vì gộp chung mù mờ, và
        # sẵn sàng cho việc chuyển sang async_execution song song sau
        # này mà không phải đụng lại logic gán agent.
        shared_agents = {}   # role không-coder → 1 Agent dùng chung
        task_agents   = {}   # task_id (coder) → Agent riêng của task đó
        agent_ids     = {}   # key (role hoặc task_id) → agent_id hiển thị UI
        all_agents    = []   # list phẳng để đưa vào Crew(agents=...)

        for item in task_plan:
            if self._should_stop(): return ""
            role     = item.get("target_role", "Researcher")
            task_id  = item.get("task_id", "?")
            is_coder = role.lower() in ("coder", "dev", "tester")

            if is_coder:
                agent = self._agent_factory.create_by_role(role)
                task_agents[task_id] = agent
                all_agents.append(agent)
                aid = f"A_{role[:4].upper()}{task_id}"
                agent_ids[task_id] = aid
            else:
                if role not in shared_agents:
                    agent = self._agent_factory.create_by_role(role)
                    shared_agents[role] = agent
                    all_agents.append(agent)
                    agent_ids[role] = f"A_{role[:4].upper()}"
                aid = agent_ids[role]

            event_bus.publish("AGENT_STATUS",
                event=_Shim(aid, "🟡 Đang chuẩn bị...", ""))
            event_bus.publish("CMD_RUN",
                agent_id=aid,
                command=f"spawn-agent --role={role}")
            event_bus.publish("CMD_RESULT",
                agent_id=aid,
                output=f"✓ Agent [{role}] sẵn sàng",
                success=True)

        # ── Tạo tasks ─────────────────────────────────────────
        # tasks_by_id: tra cứu Task object đã tạo theo task_id, dùng để
        # ráp context phụ thuộc (depends_on hoặc Researcher/Manager gần nhất)
        tasks_by_id = {}
        tasks = []
        for idx_item, item in enumerate(task_plan):
            role     = item.get("target_role", "")
            task_id  = item.get("task_id", "?")
            is_coder = role.lower() in ("coder", "dev", "tester")
            agent    = task_agents.get(task_id) if is_coder else shared_agents.get(role)
            if not agent: continue

            desc     = item.get("description", "")
            aid      = agent_ids.get(task_id if is_coder else role, "")
            filename = item.get("filename", "")  # ← tên file từ Manager

            # ── Xác định context phụ thuộc ──────────────────────
            # Ưu tiên: depends_on Manager khai báo > Researcher/Manager
            # gần nhất đứng trước task này trong plan. KHÔNG dồn toàn bộ
            # task trước đó (tránh phình prompt / vượt max_tokens).
            task_context = self._resolve_context(item, idx_item, task_plan,
                                                  tasks_by_id, is_coder)

            def make_cb(tid, r, a_id, is_code, planned_filename):
                def _cb(output):
                    result = str(output)
                    self._log(f"✅ Task {tid} [{r}] xong")

                    if self._should_stop():
                        # Process.sequential không có API "hủy giữa chừng"
                        # chính thức, nên ta raise ngay trong callback của
                        # task vừa xong để chặn CrewAI chuyển sang task kế
                        # tiếp — trước bản vá này, DỪNG chỉ có tác dụng
                        # trước khi crew.kickoff() bắt đầu chạy.
                        self._log(f"🛑 Dừng crew sau task {tid} theo yêu cầu")
                        raise _StopCrewRequested(
                            f"Đã dừng theo yêu cầu sau task {tid}")

                    event_bus.publish("CMD_RUN", agent_id=a_id,
                        command=f"execute_task(id={tid})")

                    saved_files = []
                    if is_code:
                        saved_files = self._save_code_blocks(
                            result, tid, r, a_id, planned_filename)

                    event_bus.publish("CMD_RESULT",
                        agent_id=a_id,
                        output=(
                            f"Task {tid} xong\n"
                            + (f"Files: {', '.join(saved_files)}\n"
                               if saved_files else "")
                            + f"Preview:\n{result[:300]}"
                        ),
                        success=True)

                    event_bus.publish("AGENT_STATUS",
                        event=_Shim(a_id, "🟢 Đang đợi...", f"Task {tid} xong"))
                    event_bus.publish("TASK_DONE",
                        task_id=tid, role=r, result=result[:200])
                return _cb

            try:
                task = Task(
                    description = (
                        desc + f"\n\nQUAN TRỌNG: Bọc toàn bộ code trong ```python\\n...\\n```"
                        if is_coder else desc
                    ),
                    agent = agent,
                    expected_output = (
                        f"Code Python hoàn chỉnh trong khối ```python``` "
                        f"sẽ được lưu thành file '{filename or 'output.py'}'"
                        if is_coder
                        else f"Kết quả chi tiết: {desc[:60]}"
                    ),
                    # ── QUAN TRỌNG ─────────────────────────────────────
                    # KHÔNG để CrewAI tự động dồn output của MỌI task
                    # trước đó vào đây (hành vi mặc định của
                    # Process.sequential) — prompt sẽ phình to dần theo
                    # số file đã tạo trước đó → dễ vượt max_tokens.
                    # Thay vào đó dùng task_context: chỉ Researcher/
                    # Manager gần nhất (hoặc depends_on Manager khai báo),
                    # theo đúng "hợp đồng dữ liệu" giữa Manager và Runner.
                    context = task_context,
                    callback = make_cb(task_id, role, aid, is_coder, filename),
                )
                tasks.append(task)
                tasks_by_id[task_id] = task
            except Exception as e:
                self._log(f"❌ Lỗi tạo task {task_id}: {e}")

        if not tasks:
            self._log("⚠️ Không tạo được task!")
            return ""

        # ── Chạy Crew ─────────────────────────────────────────
        agents = all_agents
        self._log(f"👥 Crew: {len(agents)} agents | {len(tasks)} tasks")

        for aid in set(agent_ids.values()):
            event_bus.publish("AGENT_STATUS",
                event=_Shim(aid, "🟡 Đang thực thi...", ""))

        event_bus.publish("CREW_START", goal=big_goal, agent_count=len(agents))
        event_bus.publish("CMD_RUN", agent_id="CREW",
            command=f"crew.kickoff(goal='{big_goal[:50]}')")

        try:
            self._active_crew = Crew(
                agents=agents, tasks=tasks,
                process=Process.sequential, verbose=True)

            result = self._active_crew.kickoff()
            self._log_token_usage(result)

            event_bus.publish("CMD_RESULT",
                agent_id="CREW",
                output=f"✅ Crew xong!\n📁 {OUTPUT_DIR}\n{str(result)[:300]}",
                success=True)

            self._open_output_dir()
            event_bus.publish("CREW_DONE", result=str(result)[:500])
            if self.notifier:
                self.notifier.on_crew_done(result)

            return str(result)

        except _StopCrewRequested as e:
            msg = str(e)
            self._log(f"🛑 {msg}")
            event_bus.publish("CMD_RESULT",
                agent_id="CREW", output=f"🛑 {msg}", success=True)
            event_bus.publish("CREW_DONE", result=msg)
            return ""

        except Exception as e:
            err = str(e)[:300]
            self._log(f"❌ Crew lỗi: {err}")
            event_bus.publish("CMD_RESULT",
                agent_id="CREW", output=f"❌ LỖI:\n{err}", success=False)
            event_bus.publish("AGENT_ERROR", agent_id="CREW", error=err)
            raise

    # ----------------------------------------------------------
    # ROLE có thể coi là "nguồn thông tin" (research/plan) mà Coder
    # nên nhận context — khớp với bước 2 (RoleMapper) trong tài liệu
    # kiến trúc: nhiều biến thể tên đều quy về cùng một nhóm.
    _CONTEXT_SOURCE_ROLES = ("researcher", "manager", "analyst")

    def _resolve_context(self, item: dict, idx_item: int,
                          task_plan: list, tasks_by_id: dict,
                          is_coder: bool):
        """
        Quy tắc phụ thuộc context (theo hợp đồng Manager ↔ Runner):
        1) Nếu task khai báo "depends_on": [id,...] → dùng đúng các
           Task đó làm context (ưu tiên cao nhất).
        2) Nếu không, và đây là task Coder/Dev/Tester → lấy Task
           Researcher/Manager/Analyst GẦN NHẤT đứng trước nó trong
           task_plan (không dồn toàn bộ mọi task trước đó).
        3) Task không phải Coder (vd Researcher) → context=None,
           để CrewAI dùng hành vi mặc định của nó.
        """
        depends_on = item.get("depends_on")
        if depends_on:
            ctx = [tasks_by_id[d] for d in depends_on if d in tasks_by_id]
            return ctx or None

        if not is_coder:
            return None

        for prev in reversed(task_plan[:idx_item]):
            prev_role = str(prev.get("target_role", "")).lower()
            if prev_role in self._CONTEXT_SOURCE_ROLES:
                prev_id = prev.get("task_id")
                if prev_id in tasks_by_id:
                    return [tasks_by_id[prev_id]]
                break  # task nguồn gần nhất chưa tạo được → không có context
        return []

    # ----------------------------------------------------------
    def _save_code_blocks(self, text: str, task_id,
                          role: str, agent_id: str,
                          planned_filename: str = "") -> list:
        """
        Parse code block → lưu file với tên có nghĩa.
        Ưu tiên: planned_filename > tên trong code > task_X_Y
        """
        pattern = r"```(\w*)\n(.*?)```"
        matches = re.findall(pattern, text, re.DOTALL)
        saved   = []

        if matches:
            for idx, (lang, code) in enumerate(matches):
                lang = lang.lower().strip() or "txt"
                ext  = EXT_MAP.get(lang, lang if lang.isalpha() else "txt")

                # Ưu tiên tên file từ Manager plan
                if planned_filename and idx == 0:
                    fname = planned_filename
                    # Đảm bảo đúng extension
                    if not fname.endswith(f".{ext}"):
                        base = os.path.splitext(fname)[0]
                        fname = f"{base}.{ext}"
                else:
                    # Thử đọc tên file từ comment đầu code
                    fname = self._extract_filename_from_code(code, ext)
                    if not fname:
                        fname = f"module_{idx+1}.{ext}"

                # Chặn path traversal (../, đường dẫn tuyệt đối...)
                fname = _safe_filename(fname, fallback=f"module_{idx+1}.{ext}")
                fpath = os.path.join(OUTPUT_DIR, fname)

                # Tránh ghi đè — thêm số nếu trùng tên (kể cả file đầu
                # tiên: nếu chạy lại cùng plan / trùng planned_filename
                # với task khác, không được âm thầm ghi đè file cũ)
                if os.path.exists(fpath):
                    base, e = os.path.splitext(fname)
                    fname = f"{base}_{idx+1}{e}"
                    fpath = os.path.join(OUTPUT_DIR, fname)

                # ✅ Tạo thư mục con nếu fname có đường dẫn (vd core/schemas/x.json)
                os.makedirs(os.path.dirname(fpath), exist_ok=True)

                try:
                    with open(fpath, "w", encoding="utf-8") as f:
                        f.write(code.strip())
                    event_bus.publish("FILE_CREATE",
                        filepath=fpath.replace("\\", "/"),
                        content=code.strip(),
                        agent_id=agent_id)
                    self._log(f"💾 {fname} ({len(code):,} ký tự)")
                    saved.append(fname)
                except Exception as e:
                    self._log(f"❌ Lỗi lưu {fname}: {e}")

        else:
            # Không có code block → lưu text
            if role.lower() in ("coder", "dev", "tester"):
                self._log(f"⚠️ Task {task_id} [{role}] KHÔNG có code block hợp lệ "
                           f"(có thể bị cắt ngắn hoặc model từ chối viết code) "
                           f"— chỉ lưu được text thô, không có file .py mong đợi!")
            if planned_filename:
                base = os.path.splitext(planned_filename)[0]
                fname = f"{base}.txt"
            else:
                fname = f"result_task{task_id}.txt"
            fname = _safe_filename(fname, fallback=f"result_task{task_id}.txt")
            fpath = os.path.join(OUTPUT_DIR, fname)
            os.makedirs(os.path.dirname(fpath), exist_ok=True)
            try:
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(text)
                event_bus.publish("FILE_CREATE",
                    filepath=fpath.replace("\\", "/"),
                    content=text, agent_id=agent_id)
                self._log(f"💾 {fname} (text output)")
                saved.append(fname)
            except Exception as e:
                self._log(f"❌ Lỗi lưu {fname}: {e}")

        return saved

    def _extract_filename_from_code(self, code: str, ext: str) -> str:
        """
        Đọc tên file từ comment đầu code.
        VD: # calculator.py  hoặc  # filename: app.py
        """
        lines = code.strip().split("\n")
        for line in lines[:3]:
            line = line.strip()
            if line.startswith("#"):
                # Tìm pattern: # something.py
                import re
                m = re.search(r'[\w\-]+\.(' + ext + r'|py|js|html)', line)
                if m:
                    return m.group(0)
        return ""

    def _open_output_dir(self):
        try:
            if sys.platform == "win32":
                os.startfile(OUTPUT_DIR)
                self._log(f"📂 Mở: {OUTPUT_DIR}")
        except Exception:
            pass

    def _log_token_usage(self, result):
        try:
            usage = (getattr(result, "token_usage", None) or
                     getattr(result, "usage_metrics", None))
            if usage:
                total = (getattr(usage, "total_tokens", 0) or
                         getattr(usage, "total_token_count", 0) or 0)
                if total:
                    event_bus.publish("LLM_CALL",
                        agent_id="CREW", tokens=total, model="summary")
                    self._log(f"📊 Tổng token: {total:,}")
        except Exception:
            pass

    def stop(self):
        if self.stop_flag:
            self.stop_flag.set()

    def _should_stop(self):
        return self.stop_flag is not None and self.stop_flag.is_set()

    def _log(self, msg):
        if self.notifier:
            self.notifier.log(msg)
        else:
            print(f"[CrewRunner] {msg}")


class _Shim:
    def __init__(self, agent_id, status, task=""):
        self.agent_id = agent_id
        self.status   = status
        self.task     = task