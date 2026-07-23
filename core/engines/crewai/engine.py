# core/engines/crewai/engine.py
# ============================================================
#  CREWAI ENGINE — CEO của toàn bộ hệ thống CrewAI
#
#  Nguyên tắc:
#  - KHÔNG tự tạo Agent, LLM, Task
#  - KHÔNG tự update UI
#  - KHÔNG tự chạy Crew
#  Chỉ GỌI các module khác và điều phối.
# ============================================================

import threading
import os

from core.engines.crewai.services.runner    import CrewRunner
from core.engines.crewai.services.logger    import CrewLogger
from core.engines.crewai.utils.ui_notifier  import UINotifier
from core.engines.crewai.factories.llm_factory import LLMFactory
from core.monitoring.event_bus_1             import event_bus


class CrewAIEngine:
    """
    CEO của hệ thống CrewAI.
    Orchestrator gọi engine.run_goal() là xong.
    """

    def __init__(self, orchestrator=None):
        self.orchestrator = orchestrator
        self._stop_flag   = threading.Event()
        self._thread      = None

        # Khởi tạo các module con
        self._notifier = UINotifier(orchestrator=orchestrator)
        self._logger   = CrewLogger(log_dir="logs")
        self._runner   = CrewRunner(
            notifier  = self._notifier,
            stop_flag = self._stop_flag,
        )

        self._check_ready()

    # ----------------------------------------------------------
    def run_goal(self, big_goal: str, task_plan: list = None,
                 images: list = None):
        """
        Entry point duy nhất từ Orchestrator.
        Chạy trong thread riêng, không block UI.
        """
        # Reset stop flag
        self._stop_flag.clear()

        self._thread = threading.Thread(
            target = self._run_in_thread,
            args   = (big_goal, task_plan or [], images or []),
            daemon = True,
        )
        self._thread.start()

    # ----------------------------------------------------------
    def request_stop(self):
        """Dừng toàn bộ engine — gọi từ nút DỪNG trên UI"""
        self._stop_flag.set()
        self._runner.stop()
        self._notifier.log("🛑 Engine nhận lệnh dừng, đang kết thúc gracefully...")
        event_bus.publish("ENGINE_STOPPED")

    # ----------------------------------------------------------
    def _run_in_thread(self, big_goal: str, task_plan: list,
                       images: list):
        """Luồng chạy thật — không đụng UI trực tiếp"""
        try:
            self._notifier.log("⚡ CrewAI Engine khởi động...")
            event_bus.publish("ENGINE_START", goal=big_goal)

            if images:
                self._notifier.log(f"🖼️ Nhận {len(images)} ảnh đính kèm")

            if not task_plan:
                self._notifier.log("⚠️ Không có kế hoạch — Engine dừng")
                return

            self._notifier.log(
                f"📋 Nhận kế hoạch {len(task_plan)} bước từ Manager"
            )

            # Giao cho Runner thực thi
            result = self._runner.run(big_goal, task_plan)

            if result:
                self._logger.log(f"RESULT: {result[:500]}")

        except Exception as e:
            self._notifier.on_error(str(e))
            import traceback
            print(traceback.format_exc())

    # ----------------------------------------------------------
    def _check_ready(self):
        """Kiểm tra môi trường và báo cáo"""
        providers = LLMFactory.available_providers()
        if providers:
            self._notifier.log(
                f"✅ CrewAI Engine sẵn sàng | Providers: {', '.join(providers)}"
            )
        else:
            self._notifier.log(
                "⚠️ Chưa có API key! Set GEMINI_API_KEY trong .env"
            )

    @property
    def is_running(self) -> bool:
        return (self._thread is not None
                and self._thread.is_alive()
                and not self._stop_flag.is_set())
