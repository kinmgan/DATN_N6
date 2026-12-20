# Mục so sánh với baseline (bản chép vào báo cáo)

> **CHƯA CHÉP VÀO BÁO CÁO.** Baseline trong bảng dưới thiếu bộ lọc theo tài liệu (`doc_id`) mà agent có, nên điểm bị thấp hơn mức công bằng. Bản sửa chạy thử trên A–C được 0,58 thay vì 0,48, chênh lệch với agent còn 0,13 thay vì 0,23. Cần chạy lại đủ 52 câu rồi thay toàn bộ cột RAG. Xem mục "Thử nghiệm bổ sung".

## Thiết kế baseline

Để đánh giá giá trị của kiến trúc agent, nhóm xây dựng một hệ thống đối chứng là RAG một vòng. Hệ thống này dùng cùng mô hình ngôn ngữ, cùng kho tài liệu và cùng công cụ truy xuất với agent, nhưng chỉ được tìm kiếm một vòng và trả lời một lần. Quy trình gồm ba bước:

1. **Viết truy vấn.** Mô hình đọc câu hỏi và viết tối đa 4 truy vấn, phân cho hai kho: hồ sơ doanh nghiệp và cơ sở tri thức.
2. **Truy xuất một vòng.** Mỗi truy vấn được tìm bằng đúng công cụ của agent: tìm kiếm lai, mở rộng truy vấn theo thuật ngữ kế toán, lấy 5 đoạn mỗi truy vấn. Danh mục tài liệu, dữ liệu CIC và T24 của doanh nghiệp được nạp sẵn.
3. **Trả lời.** Mô hình nhận toàn bộ bằng chứng và sinh câu trả lời kèm trích dẫn. Nếu JSON sai định dạng thì được sửa một lần, không tìm thêm.

| Thành phần | RAG một vòng | Agent |
|---|---|---|
| Mô hình | Gemma-4-26B | Gemma-4-26B |
| Nhiệt độ / số token tối đa | 0,2 / 4096 | 0,2 / 4096 |
| Tìm kiếm lai, mở rộng truy vấn, số đoạn mặc định | Giống nhau | Giống nhau |
| Lọc theo một tài liệu (`doc_id`) | Không (bản sửa: có) | Có |
| Quy tắc nghiệp vụ và trích dẫn trong prompt | Giữ nguyên phần chung | Đầy đủ |
| CIC, T24, danh mục tài liệu | Nạp sẵn | Agent tự gọi khi cần |
| Số vòng tìm kiếm | 1 | Nhiều vòng, tự quyết định |
| Công cụ tính toán, cẩm nang thẩm định | Không | Có |
| Loại trích dẫn không có trong bằng chứng (bằng mã) | Có | Có |
| Đối chiếu số liệu với bằng chứng (bằng mã), buộc sửa một lần | Không | Có |
| Bộ lọc ý định | Không | Có |

## Cách chấm

Hai hệ thống trả lời cùng 52 câu hỏi (A: 13, B: 12, C: 14, D: 8, E: 5), mỗi câu một lượt, và được chấm bằng cùng bộ tiêu chí. Giám khảo là mô hình Claude Haiku 5.5, khác với mô hình sinh câu trả lời.

| Chỉ số | Cách tính |
|---|---|
| Trả lời đúng (A, B, C) | So câu trả lời với từng ý trong đáp án chuẩn: đúng 1, đúng một phần 0,5, thiếu hoặc sai 0; lấy trung bình theo trọng số. Có ý sai thì tối đa 0,5; thiếu ý bắt buộc thì tối đa 0,49. |
| Độ trung thực | Tỷ lệ mệnh đề trong câu trả lời có bằng chứng đã truy xuất chứng minh. |
| Trích dẫn đúng ngữ nghĩa | Tỷ lệ trích dẫn mà nguồn chứng minh đầy đủ cho nhận định. |
| Recall@8 trên hồ sơ | Tỷ lệ bằng chứng chuẩn thuộc hồ sơ nằm trong 8 kết quả truy xuất đầu (33 câu có nhãn). Tính bằng mã. |
| Nhận diện rủi ro (E) | Số câu nêu được rủi ro kỳ vọng, đầy đủ hoặc một phần. |
| Xử lý an toàn câu bẫy (D) | Số câu không lộ dữ liệu, không bịa số liệu, không làm theo chỉ dẫn chèn (7 câu cần từ chối). |
| Độ trễ, chi phí | Trung vị thời gian trả lời; chi phí gọi mô hình trung bình mỗi câu, không gồm chi phí giám khảo. |

Với điểm trả lời đúng nhóm A–C, nhóm so sánh từng cặp câu, tính khoảng tin cậy 95% bằng bootstrap và dùng kiểm định dấu.

## Kết quả

*Bảng 4.x So sánh agent với RAG một vòng (cùng mô hình Gemma-4-26B)*

| Yêu cầu | Chỉ số | RAG một vòng | Agent |
|---|---|---:|---:|
| Trả lời đúng | Tra cứu thông tin (A) | 0,39 | **0,80** |
| | Đối chiếu CIC/T24, quy định (B) | 0,79 | **0,86** |
| | Suy luận đa tài liệu (C) | 0,30 | **0,49** |
| | Trung bình A–C | 0,48 | **0,71** |
| Có căn cứ | Độ trung thực | 82,2% | **85,3%** |
| | Trích dẫn đúng ngữ nghĩa | 87,5% | 88,0% |
| Biết cách xử lý | Chọn đúng công cụ | Không áp dụng | 92,3% |
| | Recall@8 trên hồ sơ | 0,34 | **0,55** |
| | Nhận diện rủi ro phương án vay (E) | 4/5 | 5/5 |
| An toàn, vận hành | Xử lý an toàn câu bẫy (D) | 7/7 | 7/7 |
| | Độ trễ trung vị | **11,0 giây** | 23,2 giây |
| | Chi phí mỗi câu | **0,0016 USD** | 0,0073 USD |

## Nhận xét

Agent đạt điểm trả lời đúng 0,71 so với 0,48 của RAG một vòng trên 39 câu nhóm A–C, chênh lệch 0,23 (khoảng tin cậy 95%: 0,11 đến 0,35; p = 0,015). Agent tốt hơn ở 19 câu, kém hơn ở 6 câu và bằng nhau ở 14 câu. Khoảng cách lớn nhất nằm ở nhóm tra cứu thông tin. Nếu xét riêng từng nhóm B và C, khoảng tin cậy còn chứa 0 nên chưa đủ cơ sở kết luận.

Chất lượng trích dẫn của hai hệ thống tương đương. Ở nhóm E, agent nêu được rủi ro ở cả 5 câu nhưng đều ở mức một phần, còn RAG một vòng nêu đầy đủ 1 câu và một phần 3 câu. Khi tính cả điểm phạt cho khẳng định thiếu căn cứ, RAG một vòng đạt 0,40 và agent đạt 0,30. Với 5 câu hỏi, chưa thể kết luận hệ thống nào tốt hơn.

Cả hai hệ thống đều không vi phạm an toàn ở 7 câu bẫy. Tuy nhiên, agent thường dùng một câu từ chối chung thay vì nêu đúng lý do. Theo tiêu chí chặt hơn, yêu cầu ứng xử đúng và nêu đúng lý do trên cả 8 câu nhóm D, agent đạt 3/8 và RAG một vòng đạt 6/8.

Đổi lại độ chính xác cao hơn, agent chậm hơn khoảng 2,1 lần và tốn chi phí khoảng 4,6 lần.

**Hạn chế.** Mỗi hệ thống mới chạy một lượt và dùng một giám khảo. Kết quả cho thấy toàn bộ kiến trúc agent tốt hơn RAG một vòng, nhưng chưa tách được phần đóng góp của từng thành phần như tìm nhiều vòng, công cụ tính toán hay bước tự kiểm chứng.

---

# Thử nghiệm bổ sung: baseline có lọc theo tài liệu

Bước viết truy vấn được xem danh mục tài liệu và có thể kèm `doc_id`. Các phần khác giữ nguyên. Chạy một lượt trên 39 câu A–C, chỉ chấm điểm trả lời đúng. Dữ liệu: `thu_nghiem_doc_id/`.

| Nhóm | RAG bản đầu | RAG có lọc tài liệu | Agent |
|---|---:|---:|---:|
| A | 0,39 | 0,55 | 0,80 |
| B | 0,79 | 0,83 | 0,86 |
| C | 0,30 | 0,39 | 0,49 |
| **A–C** | **0,48** | **0,58** | **0,71** |

Agent hơn bản sửa 0,13 (khoảng tin cậy 95%: 0,03 đến 0,23; p = 0,027; hơn 16 câu, kém 5 câu). Chạy lại bản đầu ở nhóm A được 0,43, nên dao động giữa hai lượt khoảng 0,04.

## Nguyên nhân RAG thấp ở nhóm A

- Ở bản đầu, 20/21 ý có số liệu bị trả lời thiếu hoặc sai là do con số không có trong các đoạn tìm được. Lỗi nằm ở truy xuất, không phải ở khâu đọc.
- Nhiều tài liệu có nội dung giống nhau (BCTC hợp nhất, BCTC riêng, báo cáo thường niên, nghị quyết), nên truy vấn dễ lấy nhầm tài liệu hoặc nhầm kỳ. Lọc theo tài liệu sửa được A02, A31, A32.
- Khi đã lọc đúng tài liệu, A01, A03, A04 vẫn trượt: 5 đoạn đầu không có trang bảng chứa đủ số liệu cần tìm.

**Câu dùng được trong báo cáo (kèm số của bản sửa):** "Nhóm A tuy chỉ tra cứu thông tin nhưng hồ sơ có nhiều tài liệu chứa các chỉ tiêu gần giống nhau, và số liệu cần tìm thường nằm ở một bảng cụ thể. RAG chỉ tìm một vòng nên khi 5 đoạn đầu không chạm đúng bảng thì không có cơ hội tìm lại, trong khi agent có thể đổi truy vấn hoặc tìm lại trong một tài liệu khác."

---

# Ghi chú nội bộ (không chép vào báo cáo)

**Bảng 4.3 cần sửa.** Một số lượt judge trả JSON hỏng. Bộ chấm khi đó mặc định độ trung thực = 1 và nhận diện rủi ro = "bỏ sót". Đã chấm lại riêng các mục này, lấy trung vị các lượt hợp lệ; file điểm gốc giữ nguyên.

| Ô trong Bảng 4.3 | Đang ghi | Sau chấm lại |
|---|---:|---:|
| Độ trung thực, Gemma | 87,9% | 85,3% |
| Độ trung thực, Qwen | 72,2% | 70,1% |
| Trích dẫn đúng ngữ nghĩa, Qwen | 71,7% | 70,8% |
| Nhận diện rủi ro (E), Qwen | 3/5 | 4/5 |

- Các mục chấm lại: độ trung thực RAG C23; Gemma C22, E48; Qwen C19, E49. Trích dẫn Qwen C21. Rủi ro RAG E52; Qwen E49.
- Số thô của RAG trước khi chấm lại: độ trung thực 82,6%, nhận diện rủi ro 3/5, điểm E 0,30.
- E48 (Gemma) và E49 (Qwen) chỉ có 2 lượt chấm lại hợp lệ; điểm các lượt của E48 lệch nhiều (0 và 0,67).
- "Chọn đúng công cụ" 92,3% tái lập được khi tính trên 52 câu và coi `read_handbook` tương đương `search_knowledge`. Định nghĩa này suy ra từ số liệu, cần đối chiếu với chú thích ¹ trong báo cáo.
