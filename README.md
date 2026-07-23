# 🤖 Multi-Agent System Manager

**Nền tảng desktop giúp bạn "thuê" một đội ngũ AI Agent, giao mục tiêu bằng lời nói bình thường, và xem chúng tự làm việc theo thời gian thực — ngay trước mắt bạn.**

---

## Dự án này làm được gì?

Bạn gõ một mục tiêu, ví dụ:

> *"Viết cho tôi 1 website landing page giới thiệu quán cà phê, có trang chủ, trang menu, trang liên hệ"*

Và chỉ vài phút sau:

- Một **AI quản lý** đọc yêu cầu, tự chia nhỏ thành các đầu việc cụ thể (file nào, ai làm, làm gì)
- Một **đội ngũ AI Agent** (Researcher, Coder, Analyst, Tester...) lần lượt vào việc, viết code thật
- Bạn **xem trực tiếp** từng agent đang nghĩ gì, gọi tool gì, code ra sao — như đang xem qua vai lập trình viên
- File code được **tự động lưu** đúng tên, đúng vị trí, ngay khi agent viết xong
- Bạn có thể **dừng lại bất cứ lúc nào** nếu thấy sai hướng

Nói cách khác: đây là bảng điều khiển (control room) cho một **studio phần mềm chạy hoàn toàn bằng AI**, và bạn là người duy nhất ngồi trong phòng giám sát.

---

## Các khả năng chính

### 🎯 Giao việc bằng ngôn ngữ tự nhiên
Không cần biết code, không cần viết prompt kỹ thuật. Gõ mục tiêu như nói chuyện bình thường, có thể đính kèm ảnh minh họa (mockup, ảnh tham khảo) để AI hiểu rõ hơn ý bạn muốn.

### 🧠 AI tự lập kế hoạch, không cần bạn chia việc
Bạn không cần tự tay chia nhỏ công việc. Một AI "quản lý" đọc mục tiêu, tự thiết kế cấu trúc project nhiều file, tự phân vai cho từng phần việc — giống một Tech Lead thật sự lên kế hoạch trước khi giao việc cho team.

### 👀 Xem AI làm việc theo thời gian thực — không phải chờ kết quả cuối
Đây là điểm khác biệt lớn nhất so với chatbot thông thường: bạn không gõ câu hỏi rồi chờ 1 câu trả lời dài. Bạn **theo dõi trực tiếp**:
- Agent nào đang chạy, đang ở bước nào
- Agent đang gọi tool gì, tốn bao nhiêu token
- Code đang được viết ra sao, khác gì so với bản trước (diff)
- Terminal log các lệnh AI thực thi

### 📊 4 màn hình giám sát, mỗi màn hình 1 góc nhìn
| Màn hình | Bạn thấy gì |
|---|---|
| **Dashboard** | Ô nhập mục tiêu, bảng kế hoạch, danh sách agent, log tổng quan |
| **Table** | 5 panel chi tiết: Agents / Console / Workflow / Metrics / Runtime |
| **List** | Cây file thay đổi + xem diff code, terminal quan sát lệnh AI, đếm lỗi/tool call |
| **Member** | Sơ đồ tổ chức đội AI dạng bong bóng trực quan — kéo thả, thêm/xóa nhân sự AI, gán công cụ |

### 🧰 Trang bị "vũ khí" cho từng AI Agent — 109 công cụ có sẵn
Mỗi Agent trong sơ đồ có thể được trang bị công cụ thật: tìm kiếm web, đọc/ghi file, truy vấn database, chạy code trong sandbox, tạo hình ảnh, tự động hóa app bên ngoài (Zapier, Slack...) — chọn từ kho **109 tool đã tích hợp sẵn**, không cần tự viết.

### 🏢 Xây sơ đồ tổ chức AI của riêng bạn
Không giới hạn ở 1 loại AI. Bạn tự thêm Giám đốc, Quản lý, Nhân viên AI theo đúng cấu trúc bạn muốn — mỗi "nhân sự" là 1 bong bóng có thể kéo thả, có file code riêng để bạn tùy biến sâu hơn khi cần.

### 🔄 Tự phục hồi khi lỗi
Nếu 1 nhà cung cấp AI (Gemini) bị quá tải hoặc lỗi, hệ thống **tự động chuyển sang nhà cung cấp dự phòng** (Groq → OpenRouter) mà không làm gián đoạn công việc đang chạy.

### 🛑 Toàn quyền kiểm soát
Nút Dừng hoạt động an toàn ở bất kỳ thời điểm nào — không để lại tiến trình treo, không mất dữ liệu đã tạo ra trước đó.

---

## Dành cho ai?

- Người muốn **tự động hóa việc viết code/tài liệu nhiều file** mà không cần ngồi prompt từng bước với chatbot
- Người muốn **hiểu rõ AI đang làm gì**, không chấp nhận kiểu "hộp đen" chỉ đưa ra kết quả cuối
- Người muốn **thiết kế đội ngũ AI theo ý mình** (bao nhiêu agent, vai trò gì, công cụ gì) thay vì dùng 1 AI đa năng chung chung

---

## Trạng thái hiện tại

| Tính năng | Trạng thái |
|---|---|
| Nhập mục tiêu, AI lập kế hoạch tự động | ✅ Hoạt động |
| Theo dõi agent thời gian thực (Dashboard/Table/List) | ✅ Hoạt động |
| Tự lưu file code khi agent hoàn thành | ✅ Hoạt động |
| Tự chuyển đổi nhà cung cấp AI khi lỗi | ✅ Hoạt động |
| Sơ đồ tổ chức AI kéo-thả + 109 tool | ✅ Hoạt động |
| Kanban board theo dõi tiến độ | 🚧 Đang phát triển |
| Agent tự dùng tool thật khi thực thi (đang chỉ dùng 4 vai trò cố định) | 🚧 Đang phát triển |

---

## Yêu cầu để chạy

- Python 3.12
- API key ít nhất 1 trong 3: `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` (khai báo trong file `.env`)

```bash
pip install -r requirements.txt
python main.py
```
📁 Cấu trúc toàn bộ dự án
main.py — Điểm khởi chạy app, tạo tất cả UI frames, kết nối Orchestrator với Dashboard + TableView + ListView.

tab/ — Giao diện
dashboard_view.py — Màn hình chính: ô nhập mục tiêu, đính kèm ảnh, nút GỬI + DỪNG, bảng kế hoạch trái, danh sách agent phải, log realtime. Thread-safe hoàn toàn.
table_view.py — Màn hình quan sát agent 5 panel: Agents, Console, Workflow, Metrics, Runtime. Nhận data từ TelemetryBridge realtime.
list_view.py — Màn hình hoạt động AI: File Tree + Diff Viewer (xem code thay đổi), CMD Observer (terminal quan sát lệnh AI), Log Console (đếm tool calls/lỗi/file).
board_view.py — Kanban board, chưa phát triển.
member_view.py — Màn hình thành viên, chưa phát triển.
config.py (tab) — Màu sắc UI và GEMINI_API_KEY.

agents/ — AI lập kế hoạch
manager_agent.py — Gọi Gemini thiết kế cấu trúc project nhiều file, chia task cho từng role, trả về JSON plan có filename cụ thể, tự động retry khi 503.

core/ — Engine trung tâm
orchestrator.py — Điều phối trung tâm: nhận goal từ UI → gọi ManagerAgent lập kế hoạch → giao CrewAIEngine thực thi. Kết nối TelemetryBridge với TableView + ListView.

core/engines/crewai/
engine.py — CEO của CrewAI: không tự làm gì, chỉ điều phối UINotifier + CrewLogger + CrewRunner. Có stop_flag để dừng an toàn.
config.py — Load API key theo thứ tự: .env → biến môi trường → tab/config.py cũ. Fallback tự động.
callbacks.py — Bắt events từ CrewAI: LLM start/end (lấy token), tool start/end, agent action → publish lên EventBus.

core/engines/crewai/factories/
llm_factory.py — Tạo LLM với retry tự động khi 503, fallback Gemini → Groq → OpenRouter. Dùng LiteLLM callback để đếm token thật.
agent_factory.py — Tạo Agent theo role (Researcher/Coder/Analyst/Tester), không dùng tools để tránh lỗi Python 3.12, tắt use_system_prompt.
task_factory.py — Tạo Task từ JSON plan, callback tự động parse code block và lưu file sau khi task xong.

core/engines/crewai/services/
runner.py — Chạy Crew: tạo agents → tạo tasks → kickoff. Tự parse code block từ output → lưu file đúng tên (từ Manager plan), publish CMD events cho ListView.
logger.py — Ghi log CrewAI ra file logs/crew_*.log.

core/engines/crewai/utils/
role_mapper.py — Ánh xạ role string về dạng chuẩn, trả về màu hex cho UI.
ui_notifier.py — Lắng nghe EventBus → đẩy lên Dashboard thread-safe. Tất cả update UI đi qua đây.

core/monitoring/
event_bus.py — Trung tâm phát sóng: ai cũng publish(), ai cũng subscribe(). Không ai biết ai đang nghe.
models.py — DataClass: AgentInfo, AgentEvent, TaskRecord.
agent_monitor.py — Lắng nghe EventBus, lưu trạng thái từng agent vào dict có Lock thread-safe.
message_bus.py — Lưu lịch sử tin nhắn giữa các agent.
telemetry_bridge.py — Cầu nối EventBus → TableView + ListView. Lắng nghe mọi event (agent, LLM, tool, file, CMD) → gọi đúng API của từng UI panel.

File cấu hình gốc
.env — API keys: GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY.