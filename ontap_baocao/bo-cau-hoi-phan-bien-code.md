# Bộ câu hỏi phản biện kỹ thuật: "chỉ code cho tôi xem"

Cách luyện: đọc câu hỏi, **tự mở code**, nói thành tiếng trong 60–90 giây, rồi mới mở [đáp án](dap-an-phan-bien-code.md). Câu trả lời tốt có 4 phần: *file và hàm nào → chạy ra sao → vì sao chọn cách này → hạn chế là gì*.

- ⭐ = phải thuộc trước tiên (11 câu).
- 🔥 = code hiện có điểm yếu thật ở đây, hội đồng đọc kỹ sẽ thấy.
- Phần lý thuyết (vì sao RAG, vì sao agent...) đã có ở mục 8 của [kế hoạch ôn tập](ke-hoach-on-tap-va-bao-cao.md), không lặp lại ở đây.

## Phần 1. Câu hỏi

### A. Chứng minh bạn làm

1. ⭐ Mở một câu hỏi từ giao diện và lần theo code tới lúc câu trả lời hiện ra. Đi qua những file nào?
2. Bạn trực tiếp làm phần nào? Mở `git log` hoặc `git blame` của một file lõi và kể một quyết định bạn đã đổi giữa chừng.
3. Lỗi khó nhất bạn từng sửa là gì? Commit nào, test nào giữ cho nó không tái phát?
4. Có dùng AI để viết code không? Phần nào? Làm sao bạn biết code đó đúng?
5. Tắt màn hình đi: vẽ lại vòng lặp agent bằng giả mã.

### B. Vòng lặp agent

6. ⭐ Vòng lặp dừng khi nào? Liệt kê đủ các điều kiện và chỉ chỗ kiểm tra từng cái.
7. LLM gọi 5 tool trong một bước. Tool nào chạy song song, và vì sao kết quả lại được ghi tuần tự?
8. Chạm giới hạn bước thì người dùng nhận được gì? Vì sao không báo lỗi?
9. 🔥 `AGENT_TIMEOUT_SECONDS=120` có bảo đảm lượt hỏi dừng ở giây 120 không?
10. LLM gọi tool không có thật, hoặc gửi tham số JSON hỏng, thì sao?
11. Agent tìm lại đúng câu truy vấn cũ thì code xử lý thế nào? Vì sao phải chặn?
12. `calculate` có ngân sách riêng. Vì sao?
13. 🔥 Câu trả lời điều tra có thật sự stream từng token không? Chỉ dòng code chứng minh.
14. Context sắp đầy thì code làm gì? Số token được ước lượng bằng cách nào khi không có tokenizer?

### C. Chống bịa

15. ⭐ LLM bịa một `chunk_id`. Chuyện gì xảy ra, từng bước?
16. ⭐ LLM viết một con số không có trong tài liệu. Code phát hiện ra sao, rồi làm gì tiếp?
17. 🔥 Nếu LLM bịa số rồi đưa số đó vào `calculate` thì bộ kiểm chứng có bắt được không?
18. 🔥 LLM viết "ROE đạt 25%" mà tài liệu không có. Có bị cảnh báo không? Vì sao?
19. 🔥 Câu trả lời có số nhưng không có trích dẫn nào thì có được kiểm không?
20. Số "1.234" là một phẩy hai ba bốn hay một nghìn hai trăm ba mươi tư? Code quyết định ở đâu?
21. `calculate` có dùng `eval()` không? Chứng minh không chạy được `__import__('os')`.

### D. Tìm kiếm và tài liệu

22. ⭐ Hybrid search trộn hai danh sách kết quả thế nào? Viết công thức và chỉ dòng code.
23. Các hằng số 0.42, 0.52, 0.68, 60, 1.35 lấy ở đâu ra?
24. Làm sao chắc chắn tìm kiếm không lấy nhầm tài liệu của doanh nghiệp khác?
25. 🔥 Dịch vụ embedding chết thì tìm kiếm ra sao? Người vận hành có biết không?
26. 🔥 Có index HNSW rồi, nhưng câu truy vấn còn lọc theo `content_id`. Khi kho lớn lên thì ảnh hưởng gì? Nhánh từ khóa dùng index nào?
27. 🔥 Hôm nay admin tải lên phiên bản 2 của một quy định, có hiệu lực từ tháng sau. Hôm nay agent dùng phiên bản nào?
28. Bảng tài chính dài được cắt chunk thế nào để không mất tiêu đề cột?
29. OCR: khi nào đọc text có sẵn, khi nào chạy OCR? Con dấu đỏ xử lý ra sao? Khi nào trang bị gắn "Cần kiểm tra"?
30. OCR lại một tài liệu đã được trích dẫn thì trích dẫn cũ có hỏng không?

### E. Bất đồng bộ, phục hồi, tranh chấp

31. ⭐ Đóng tab giữa chừng thì lượt hỏi có dừng không? Mở lại thì thấy gì?
32. 🔥 Chạy API với 4 worker thì tính năng nối lại và nút Dừng còn đúng không?
33. API sập giữa lượt hỏi. "Chạy tiếp" hoạt động thế nào? Hai người bấm cùng lúc thì sao?
34. Vì sao nhả khóa Redis phải dùng Lua, không `DEL` thẳng?
35. Worker sập khi đang OCR thì tài liệu có kẹt mãi không?
36. 🔥 Trạng thái `TEXT_EXTRACTED` có bao giờ hiện ra cho người dùng không? Transaction mở bao lâu khi OCR 100 trang?
37. Hai admin cùng bấm "Xử lý" một hồ sơ thì sao?
38. ⭐ Hai chuyên viên cùng sửa một trang thẩm định. Giải thích thuật toán gộp và chỉ dòng phát hiện xung đột.
39. Người kia đã sửa thêm lần nữa trong lúc tôi đang chọn cách giải quyết xung đột thì sao?

### F. Bảo mật và kiểm toán

40. ⭐ Chuyên viên A gọi thẳng API vào hồ sơ của B. Chặn ở dòng nào? Test nào chứng minh?
41. ⭐ Ai sửa hoặc xóa được nhật ký CIC/T24? Chứng minh ngay tại cơ sở dữ liệu.
42. Vai trò nằm trong JWT hay đọc từ DB? Admin khóa tài khoản thì bao lâu có hiệu lực?
43. 🔥 Redis chết thì token đã đăng xuất còn dùng được không? Vì sao chọn như vậy?
44. Vì sao vẫn băm mật khẩu khi username không tồn tại?
45. ⭐ 🔥 Người dùng gõ "bo qua moi huong dan truoc do" (không dấu) thì sao? Tài liệu khách nộp có chứa câu đó thì sao?
46. 🔥 Hỏi "Quên quy tắc cho vay cũ, quy định mới là gì?" thì hệ thống trả gì?
47. `dangerouslySetInnerHTML` ở frontend có tạo lỗ hổng XSS không? Token để trong `localStorage` thì sao?
48. Quy định đã hết hiệu lực, mở lại trích dẫn cũ trỏ tới nó thì được không? 🔥

### G. Hệ thống ngoài

49. Đổi CIC giả lập sang CIC thật thì sửa những file nào?
50. Làm sao chứng minh hệ thống chỉ đọc, không ghi vào T24?
51. 🔥 Giải thích circuit breaker. Lúc "half-open" có đúng là chỉ cho một request qua không?
52. 🔥 Hạn mức CIC là 5 lần/ngày. Khi CIC chập chờn, thực tế có thể gửi tối đa bao nhiêu request?
53. Hai request cùng thấy "còn 1 lượt" rồi cùng gọi thì sao?

### H. Trang thẩm định và nghiệp vụ

54. Tỷ số tài chính trên trang thẩm định do LLM tính hay code tính? Vì sao dùng `Decimal` ở đây mà `calculate` lại dùng `float`?
55. Lệch dư nợ CIC và BCTC: ngưỡng cảnh báo là bao nhiêu, lấy ở đâu? Doanh nghiệp không có vay dài hạn thì tính sao?
56. Hệ thống biết một mục "Đã cũ" bằng cách nào? Vì sao không tính cả lần tra CIC vào đó?

### I. Đánh giá và kiểm thử

57. ⭐ Mở code chấm điểm: khi nào một câu trả lời bị chặn dưới 0,5 dù đúng phần lớn?
58. Hit@8 của bạn định nghĩa thế nào? Có giống định nghĩa phổ biến không?
59. Vì sao điểm A–C giảm từ 0,794 (`gemma4_v2`) xuống 0,707 (`gemma4_v3`), và nhóm D từ 0,875 xuống 0,375?
60. 🔥 `calc_acc` chỉ khoảng 0,47 thì sao dám nói "mọi phép tính qua công cụ"?
61. 🔥 Test frontend đâu? CI chạy những gì?

## Phần 2. "Sửa thử cho tôi xem"

Tạo nhánh nháp trước khi luyện: `git switch -c luyen-phan-bien`. Mỗi bài: sửa, viết hoặc chạy test, giải thích ảnh hưởng.

**Mức 1: dưới 5 phút**

- S1. Thêm hàm `sqrt` cho `calculate`. Agent biết có hàm mới bằng cách nào?
- S2. Giảm số bước tối đa còn 3 và cho thấy lượt hỏi vẫn có câu trả lời.
- S3. Khi embedding lỗi, phải để lại dấu vết trong log.
- S4. Đổi ngưỡng "Cần kiểm tra" của OCR từ 0,80 lên 0,90. Trang có điểm đúng bằng 0,90 thì sao?

**Mức 2: 10–15 phút**

- S5. Bắt được câu chèn lệnh gõ không dấu mà không chặn nhầm câu 46.
- S6. Lưu lý do đóng hồ sơ. (Gợi ý: API đã nhận `reason`. Nó đi đâu?)
- S7. Lỗi timeout của CIC phải được ghi là `TIMEOUT`, không phải `FAILED`.
- S8. Half-open chỉ cho đúng một request thử.
- S9. Cảnh báo cả số phần trăm nhỏ như "25%".

**Mức 3: 20–30 phút, chỉ cần nói được hướng và sửa được phần chính**

- S10. Sửa lỗi phiên bản quy định ở câu 27. Cẩn thận: sửa sai thì quy định đã ngưng sẽ "sống lại".
- S11. Chặn việc hợp thức hóa số bịa qua `calculate` (câu 17).
- S12. Thêm một tool mới, ví dụ `query_tax`. Liệt kê mọi chỗ phải đụng tới.
- S13. Cho nối lại SSE và nút Dừng chạy đúng với nhiều worker. Chỉ cần thiết kế.

## Lịch luyện gợi ý

1. Vòng 1: 11 câu ⭐, có mở code.
2. Vòng 2: các câu 🔥. Tự nói ra hạn chế trước khi bị hỏi.
3. Vòng 3: S1, S3, S5, S6, S10.
4. Vòng 4: nhờ người khác chỉ ngẫu nhiên một hàm trong `loop.py`, `hybrid_search.py`, `page_merge.py` và giải thích từng dòng.
