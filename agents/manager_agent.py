# agents/manager_agent.py
import queue
import json
from google import genai
from tab.config import GEMINI_API_KEY
from tab.team_bridge import save_plan_as_chart


class ManagerAgent:
    def __init__(self, task_queue: queue.Queue, orchestrator):
        self.task_queue   = task_queue
        self.orchestrator = orchestrator
        self.client       = genai.Client(api_key=GEMINI_API_KEY)

    def make_plan(self, big_goal: str):
        self.orchestrator.log_to_ui("🧠 [Manager] Đang lập kế hoạch...")

        prompt = f"""
Bạn là Trưởng phòng AI chuyên nghiệp. Nhiệm vụ của bạn là lập KẾ HOẠCH CHI
TIẾT và PHÂN CÔNG ĐỘI NGŨ để hoàn thành mục tiêu sau. Đây là bản kế hoạch
DUY NHẤT sẽ được dùng để giao việc THẬT cho từng Agent AI — KHÔNG có bước
"giao việc lại" nào khác sau đó. Vì vậy MỖI "description" PHẢI là 1 bản
đặc tả (spec) ĐẦY ĐỦ, CỤ THỂ — đủ để 1 Agent khác đọc xong là làm được
ngay, không cần hỏi lại. TUYỆT ĐỐI không viết description kiểu lặp lại tên
mục tiêu chung chung.

MỤC TIÊU: "{big_goal}"

==== QUY TẮC PHÂN CÔNG ====

1. "Researcher" — CHỈ:
   - Nghiên cứu & CHỐT RÕ yêu cầu chi tiết: phạm vi tính năng cần có, định
     dạng input/output của người dùng, ràng buộc, các trường hợp lỗi/edge
     case cần xử lý, công nghệ/thư viện Python nên dùng.
   - KHÔNG viết code.
   - Ví dụ 1 description ĐÚNG CHUẨN (viết riêng cho 1 mục tiêu "máy tính
     đơn giản", bạn phải viết tương tự nhưng bám sát ĐÚNG mục tiêu ở trên):
     "Nghiên cứu yêu cầu chi tiết cho một ứng dụng máy tính đơn giản: xác
     định các phép toán cần hỗ trợ (cộng, trừ, nhân, chia), định dạng nhập
     liệu của người dùng (ví dụ: nhập từng số và phép toán riêng, hay nhập
     cả biểu thức như '2 + 3'), và cách hiển thị kết quả. Gợi ý về xử lý
     lỗi cơ bản (ví dụ: chia cho 0)."

2. "Coder" — CHỈ:
   - Viết code Python hoàn chỉnh cho ĐÚNG 1 file cụ thể.
   - description PHẢI nêu rõ: file này chịu trách nhiệm gì, các hàm/class
     cần có (tên hàm, tham số, giá trị trả về), cách xử lý lỗi/edge case —
     đủ chi tiết để code ra được ngay không cần đoán thêm.
   - Nếu mục tiêu cần NHIỀU FILE (vd main.py, ui.py, utils.py,
     calculator.py...) → TÁCH THÀNH NHIỀU TASK CODER RIÊNG BIỆT, mỗi task
     đúng 1 file, filename khác nhau, description khác nhau theo đúng
     trách nhiệm của file đó — KHÔNG dồn nhiều file vào 1 task.

==== SỐ LƯỢNG TASK / SỐ AGENT — TỰ QUYẾT THEO ĐỘ PHỨC TẠP ====
KHÔNG có số lượng cố định. Tự đánh giá độ phức tạp của mục tiêu rồi quyết
định cần bao nhiêu Researcher + bao nhiêu Coder để hoàn thành TRỌN VẸN:
  - Mục tiêu đơn giản (1 file, ít tính năng) → có thể chỉ cần 1 Researcher
    + 1 Coder (2 task) là đủ.
  - Mục tiêu vừa (nhiều tính năng trong 1 file, hoặc 2-3 file nhỏ) →
    1 Researcher + 2-4 Coder, mỗi Coder phụ trách đúng 1 file/module.
  - Mục tiêu lớn (nhiều module độc lập) → có thể cần 2 Researcher (mỗi
    người phụ trách 1 mảng yêu cầu) + nhiều Coder tương ứng số file.
Giới hạn AN TOÀN: tối đa 12 task/lần (để sơ đồ còn đọc được). Nếu mục tiêu
quá lớn để gói gọn trong 12 task, hãy tự thu hẹp phạm vi hợp lý (vd bản MVP
tối thiểu) thay vì cố nhét hết mọi tính năng vào.

==== QUY TẮC THỨ TỰ ====
- Researcher LUÔN đứng trước (task_id nhỏ hơn) Coder liên quan tới phần
  yêu cầu mà Researcher đó vừa chốt.
- PHẢI có ít nhất 1 task Coder với filename cụ thể.
- filename phải là tên file Python có nghĩa, liên quan trực tiếp tới đúng
  phần việc của task đó (không dùng tên chung chung như "code.py").

==== OUTPUT BẮT BUỘC ====
JSON array thuần túy, KHÔNG có ```json, KHÔNG có chữ nào ngoài JSON:
[
  {{
    "task_id": 1,
    "target_role": "Researcher",
    "description": "<mô tả ĐẦY ĐỦ, CHI TIẾT, viết riêng theo ĐÚNG mục tiêu ở trên — xem ví dụ mẫu>",
    "filename": ""
  }},
  {{
    "task_id": 2,
    "target_role": "Coder",
    "description": "<mô tả ĐẦY ĐỦ, CHI TIẾT: file này làm gì, hàm nào, input/output ra sao, xử lý lỗi thế nào>",
    "filename": "ten_file_co_nghia.py"
  }}
]

Lưu ý: filename phải phù hợp với mục tiêu, ví dụ:
- "làm web scraper" → scraper.py
- "viết chatbot" → chatbot.py  
- "phân tích CSV" → data_analyzer.py
- "game rắn săn mồi" → snake_game.py
"""
        try:
            response = self.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
            )
            raw_text = response.text.strip()

            # Làm sạch markdown
            if "```" in raw_text:
                parts = raw_text.split("```")
                for part in parts:
                    part = part.strip()
                    if part.startswith("json"):
                        part = part[4:].strip()
                    if part.startswith("["):
                        raw_text = part
                        break

            plan = json.loads(raw_text.strip())

            # Validate — đảm bảo có Coder
            roles = {t.get("target_role") for t in plan}
            self.orchestrator.log_to_ui(
                f"📋 Kế hoạch {len(plan)} bước | Roles: {', '.join(roles)}"
            )

            # Tự động thêm Coder nếu thiếu
            if "Coder" not in roles:
                self.orchestrator.log_to_ui(
                    "⚠️ Thiếu Coder — tự động thêm task code...")
                # Đặt tên file thông minh từ goal
                auto_name = self._guess_filename(big_goal)
                plan.append({
                    "task_id":     len(plan) + 1,
                    "target_role": "Coder",
                    "description": f"Viết code Python hoàn chỉnh cho: {big_goal}",
                    "filename":    auto_name,
                })

            # Đảm bảo mọi task Coder đều có filename
            for task in plan:
                if task.get("target_role") == "Coder" and not task.get("filename"):
                    task["filename"] = self._guess_filename(
                        task.get("description", big_goal)
                    )

            # -- Tự sinh sơ đồ đội ngũ (Giám đốc AI -> Quản lý AI -> từng
            # Researcher/Coder) và ghi ra JSON để tab Member đọc lại bằng
            # nút "📥 Nạp kế hoạch từ Dashboard" -> "🚀 Triển khai Đội ngũ".
            # Lỗi ở bước này (vd thiếu quyền ghi file) KHÔNG được làm sập
            # luồng lập kế hoạch chính — chỉ log cảnh báo rồi tiếp tục.
            try:
                chart_path = save_plan_as_chart(plan, big_goal)
                self.orchestrator.log_to_ui(
                    f"📁 Đã tạo sơ đồ đội ngũ tại: {chart_path}\n"
                    f"   👉 Mở tab Member, bấm '📥 Nạp kế hoạch từ Dashboard' "
                    f"rồi '🚀 Triển khai Đội ngũ' để chạy thật."
                )
            except Exception as exc:
                self.orchestrator.log_to_ui(
                    f"⚠️ Không tạo được sơ đồ đội ngũ cho tab Member: {exc}"
                )

            self.orchestrator.update_plan_to_ui(plan)
            for task in plan:
                self.task_queue.put(task)

        except json.JSONDecodeError as e:
            self.orchestrator.log_to_ui(f"❌ JSON lỗi: {e}")
        except Exception as e:
            self.orchestrator.log_to_ui(f"❌ Manager lỗi: {str(e)}")
            print(f"\n🚨 [ManagerAgent] {str(e)}\n")

    def _guess_filename(self, text: str) -> str:
        """Đoán tên file Python từ mô tả mục tiêu"""
        import re
        text = text.lower()

        # Map từ khóa → tên file
        keywords = {
            "calculator": "calculator.py",
            "máy tính":   "calculator.py",
            "tính toán":  "calculator.py",
            "scraper":    "scraper.py",
            "cào":        "web_scraper.py",
            "crawl":      "crawler.py",
            "chatbot":    "chatbot.py",
            "chat":       "chatbot.py",
            "game":       "game.py",
            "rắn":        "snake_game.py",
            "todo":       "todo_app.py",
            "quản lý":    "manager.py",
            "phân tích":  "analyzer.py",
            "analyze":    "analyzer.py",
            "web":        "web_app.py",
            "api":        "api_server.py",
            "database":   "database.py",
            "cơ sở dữ":   "database.py",
            "report":     "report.py",
            "báo cáo":    "report.py",
        }

        for kw, fname in keywords.items():
            if kw in text:
                return fname

        # Fallback: lấy 2 từ đầu làm tên
        words = re.findall(r'[a-zA-Z\u00C0-\u024F]+', text)
        if words:
            name = "_".join(words[:2]).lower()
            name = re.sub(r'[^a-z0-9_]', '', name)
            return f"{name}.py" if name else "output.py"

        return "output.py"