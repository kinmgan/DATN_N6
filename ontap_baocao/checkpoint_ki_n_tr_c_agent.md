# Checkpoint: Quyết định Kiến trúc Agent & Quản lý Ngữ cảnh (Context Injection)

**Trạng thái:** Đã chốt (Approved)  
**Bối cảnh hệ thống:** Hệ thống thẩm định hồ sơ (Pháp lý, Tài chính, Phương án kinh doanh, Tài sản đảm bảo) sử dụng mô hình chạy local (Qwen3-14B), kết hợp vector search và theo dõi luồng suy luận qua Langfuse.

---

## 1. Bối cảnh & Vấn đề đặt ra
Hệ thống hiện tại lưu trữ định danh (`interaction_turn_id`, `investigation_run_id`) cùng toàn bộ bằng chứng (`evidence`) và trích dẫn (`citation`) trong cơ sở dữ liệu chính, trong khi toàn bộ dấu vết gọi công cụ (tool calls) và luồng suy luận được đẩy sang **Langfuse**.

Khi mở rộng hệ thống sang các khối nghiệp vụ thẩm định chuyên sâu theo từng tab/node trên giao diện, câu hỏi đặt ra là: **Nên chuyển sang kiến trúc Multi-Agent hay giữ nguyên Single-Agent, và làm thế nào để tối ưu hóa việc xử lý cho từng nghiệp vụ?**

---

## 2. Phân tích & Đánh giá các phương án

### Phương án 1: Kiến trúc Đa tác nhân (Multi-Agent)
* **Cơ chế:** Xây dựng một Agent điều phối (Orchestrator) để phân luồng yêu cầu đến các Agent chuyên biệt (Agent Pháp lý, Agent Tài chính, v.v.).
* **Đánh giá:**
  * **Bản chất nghiệp vụ không yêu cầu:** Các câu hỏi của người dùng và các node thẩm định trên giao diện thường nằm gói gọn trong một lĩnh vực/khối nghiệp vụ độc lập tại một thời điểm, ít có sự tương tác chéo phức tạp giữa các tác nhân. Nếu dùng Multi-Agent, Agent điều phối hầu như chỉ gọi đến một Agent con duy nhất.
  * **Độ phức tạp dư thừa:** Tăng chi phí quản lý, bảo trì, đồng thời đòi hỏi phải sửa đổi cấu trúc lưu vết (thêm định danh tác nhân con) và làm phức tạp hóa luồng dữ liệu trên Langfuse.
  * **Khó khăn trong đánh giá (Evaluation):** Bộ tiêu chuẩn đánh giá hiện tại (Eva) sẽ phải thiết kế lại hoàn toàn để đo lường từng tác nhân riêng lẻ và sự phối hợp giữa chúng.

### Phương án 2: Single-Agent với các bộ Prompt & Tool tách biệt hoàn toàn
* **Cơ chế:** Giữ một Agent nhưng kích hoạt các bộ System Prompt và danh sách Tool hoàn toàn riêng rẽ dựa trên phân loại ý định (Intent).
* **Đánh giá:**
  * Gây phân mảnh trong việc quản lý cấu hình.
  * Vẫn tạo ra gánh nặng lớn cho hệ thống Evaluation khi phải kiểm thử nhiều cấu hình độc lập.

### Phương án 3: Single-Agent Tổng quát kết hợp Bơm Ngữ cảnh Động (Dynamic Context Injection) — **[ĐƯỢC CHỌN]**
* **Cơ chế:** Duy trì một Agent trung tâm duy nhất với bộ System Prompt cốt lõi và danh sách Tool chung. Dựa vào kết quả phân loại ý định (`intent`) từ logic code (hoặc ngữ cảnh của tab/node người dùng đang thao tác), hệ thống sẽ tự động truy xuất và đính kèm (inject) một **bộ hướng dẫn chuyên biệt (Instruction Template)** vào biến ngữ cảnh trước khi thực thi.
* **Ưu điểm vượt trội:**
  * **Tận dụng tối đa sức mạnh mô hình:** Phát huy năng lực suy luận tổng quát của mô hình local (Qwen3-14B) mà vẫn đảm bảo tính chuyên sâu cho từng nghiệp vụ thẩm định.
  * **Tinh gọn & Dễ bảo trì:** Không làm phình to kiến trúc hệ thống, không cần thay đổi cấu trúc cơ sở dữ liệu hiện tại.
  * **Tối ưu hóa quy trình Evaluation:** Giữ nguyên được tính đồng nhất của đầu ra, dễ dàng kiểm soát chất lượng và mở rộng các kịch bản kiểm thử theo từng bộ hướng dẫn mà không làm vỡ cấu trúc bộ Eva cũ.
  * **Hiệu năng cao:** Kiểm soát tốt độ dài ngữ cảnh (context window) bằng cách chỉ nạp đúng hướng dẫn cần thiết cho tác vụ hiện tại.

---

## 3. Quyết định Kiến trúc Cuối cùng

1. **Giữ nguyên kiến trúc Single-Agent:** Không triển khai Multi-Agent do một Agent chuyên biệt đã đủ năng lực giải quyết triệt để các bài toán nghiệp vụ của người dùng.
2. **Áp dụng cơ chế Dynamic Context Injection:**
   * Xây dựng các bộ tài liệu hướng dẫn (Instruction Templates) tách biệt cho từng khối nghiệp vụ: *Pháp lý, Tài chính, Phương án kinh doanh, Tài sản đảm bảo*.
   * Sử dụng logic code để nhận diện `intent` (từ câu hỏi hoặc vị trí node/tab trên UI) và bơm động bộ hướng dẫn tương ứng vào ngữ cảnh của Agent trước khi gọi LLM.
3. **Giữ nguyên hạ tầng dữ liệu & Observability:**
   * Cơ sở dữ liệu tiếp tục chỉ lưu ID phiên, `evidence` và `citation`.
   * Langfuse tiếp tục đảm nhận toàn bộ việc ghi nhận luồng suy luận và gọi công cụ.

---

## 4. Các bước tiếp theo (Action Items)
- [ ] Chuẩn hóa và viết các bộ hướng dẫn chuyên biệt (Instruction Templates) cho 4 khối thẩm định.
- [ ] Xây dựng tầng logic định tuyến (Intent Router bằng code) để map đúng ngữ cảnh vào biến prompt.
- [ ] Cập nhật bổ sung các test case theo từng nhóm hướng dẫn vào bộ Evaluation hiện tại để đo lường độ chính xác.