## Tóm tắt dễ hiểu

Đây là báo cáo của Hoàng về **Tầng 1**, tức bước biến PDF hoặc ảnh thành văn bản và bảng Markdown để đưa vào RAG.

**Cách hệ thống hoạt động:**
- **Phân luồng lai (hybrid):** trang nào có lớp chữ điện tử (≥ 50 ký tự) thì đọc thẳng bằng PyMuPDF, vừa nhanh vừa chính xác. Trang scan không có chữ thì render thành ảnh rồi chạy PaddleOCR.
- **Lọc nhiễu:** bỏ khung chữ ký số CA trước khi đếm ký tự. Nếu không bỏ, một trang scan có chữ ký số sẽ bị nhận nhầm là "trang có chữ" và bỏ qua OCR. Sau đó xoá các ký tự Hán/Nhật rác mà OCR sinh ra khi đọc con dấu đỏ.
- **Tái tạo bảng:** với PDF điện tử thì dùng `find_tables()`. Với scan thì dò đường kẻ (`detect_tables_from_lines`).

**Kết quả trên 5 file (34 trang):**

| Chỉ số | Kết quả | Ý nghĩa |
|---|---|---|
| OCR-01 Phân luồng | 34/34 | Trang nào cũng được chọn đúng cách đọc |
| OCR-02 Lọc nhiễu | 7/7 vùng, 0 ký tự CJK | Không có ký tự Hán lọt vào đầu ra |
| OCR-03 Nhận diện bảng | 18/19 (94,7%) | Hỏng đúng một bảng: bảng cân đối kế toán không kẻ viền trong file ảnh |
| OCR-04 Cấu trúc bảng | 14/15 dòng (93,3%) | Một dòng bị gộp hết vào cột 1 |
| OCR-05 Tốc độ | ~1,3 s/trang (PDF chữ), ~28 s/trang (OCR trên CPU) | OCR rất chậm |

Phần 4 là phần bàn giao cho bạn: danh sách `content_id` và đáp án gốc của Thép Hoà Bình để chấm Answer Correctness / Citation Groundedness ở Tầng 2.

---

## Đánh giá thẳng thắn

Kiến trúc hybrid và mẹo lọc chữ ký CA là hợp lý và làm tốt. Nhưng **các con số "Đạt" đang làm hệ thống trông tốt hơn thực tế**, vì nhiều chỉ số không đo đúng thứ mà tên của nó nói.

**1. Không có chỉ số nào đo độ chính xác của chữ OCR ra.** Đây là lỗ hổng lớn nhất. Không có CER/WER, cũng không so khớp văn bản OCR với văn bản gốc trên 6 trang scan. Cả báo cáo OCR mà không chứng minh được OCR đọc đúng bao nhiêu phần trăm chữ.

**2. OCR-04 thực chất không đo OCR.** Cả 15 dòng kiểm định đều lấy từ Tệp 1, mà Tệp 1 là `text_layer` 100% và không đi qua PaddleOCR. Con số 93,33% đo PyMuPDF đọc bảng PDF điện tử, chứ không đo việc tái tạo bảng từ scan. Ngoài ra 15 dòng chỉ đến từ khoảng 5 bảng, mẫu quá nhỏ và tương quan với nhau.

**3. OCR-03 bị "làm đẹp" bởi cách đếm.** 5/6 bảng scan nhận diện được, nhưng 4 trong số đó là bảng tiêu đề/nơi nhận của nghị quyết, tức layout hành chính chứ không phải bảng số liệu. Bảng duy nhất có giá trị nghiệp vụ thật, **bảng cân đối kế toán scan, lại là bảng thất bại**. Với bài toán thẩm định tín dụng, BCTC scan không có đường kẻ chính là ca phổ biến nhất. Kết luận đúng là: hệ thống chưa xử lý được bảng tài chính scan.

**4. OCR-01 đạt 100% là dễ.** 26/34 trang là PDF điện tử thuần, còn Tệp 4 bị ép `force_ocr=True`. Chỉ có 7 trang (Tệp 2 và 3) thực sự thử thách logic phân luồng. Nói "7/7 trang khó" sẽ trung thực hơn "34/34".

**5. OCR-02 dùng một chỉ báo gián tiếp yếu.** "0 ký tự CJK" không chứng minh con dấu đã bị loại. Chữ trên con dấu tròn ("CÔNG TY CỔ PHẦN ĐÔNG HẢI BẾN TRE") là chữ Latin. Nếu OCR đọc méo thì nó thành rác Latin, và regex CJK không bắt được. Bản thân việc phải lọc CJK cũng cho thấy đang dùng model nhận dạng đa ngữ có tiếng Trung. Đó là gốc của vấn đề, xem phần cải thiện bên dưới.

**6. Có lỗi tính toán.** Nhóm PaddleOCR có tổng 169.749 ms / 8 trang = **21.218,6** ms/trang, không phải 21.291,5 như báo cáo ghi. Con số 28.291,5 ms/trang OCR (chia cho 6) thì đúng, nhưng thời gian đó còn bao gồm 2 trang text_layer của Tệp 2.

**7. Bộ test quá nhỏ.** Chỉ có 6 trang OCR, không có ảnh nghiêng, ảnh mờ, ảnh chụp điện thoại hay chữ viết tay. Không thể khái quát kết quả từ chừng đó.

**Hai điểm liên quan trực tiếp đến phần việc của bạn:**
- Các `content_id` dạng `11111111-0000-4000-8000-00000000000x` trông như dữ liệu seed thủ công. Nếu đúng vậy, benchmark 30 câu Tầng 2 **không đi qua pipeline OCR**, nên không phải đánh giá end-to-end. Bạn nên hỏi Hoàng các tài liệu Thép Hoà Bình được nạp bằng cách nào. Mình chưa xác minh được điều này.
- Tờ trình ghi "hạn mức tín dụng **ngắn hạn**, thời hạn **36 tháng**". Theo Thông tư 39, cho vay ngắn hạn tối đa 1 năm. Có thể ý là thời hạn duy trì hạn mức là 36 tháng, nhưng cách viết hiện tại dễ khiến LLM trả lời mâu thuẫn. Nên sửa ground truth cho rõ.

---

## Chỉ cần GPU là được?

**Không. GPU chỉ sửa được OCR-05 (tốc độ).** GPU không giúp gì cho bảng không kẻ viền, cho chữ dưới con dấu, hay cho việc thiếu chỉ số CER. Kể cả về tốc độ, vẫn có thể tăng nhiều trên CPU trước khi cần GPU.

### Tăng tốc (không cần GPU)
- **Kiểm tra pipeline PaddleOCR 3.x.** Pipeline mặc định có thể đang bật thêm các model tiền xử lý: phân loại hướng tài liệu, chống cong (unwarping), hướng dòng chữ. Với scan phẳng thì tắt `use_doc_orientation_classify`, `use_doc_unwarping` và `use_textline_orientation`. Chỗ này mình chưa thấy config thực tế của các bạn, cần kiểm tra.
- **Dùng model `mobile` thay cho `server`** cho detection, nếu đang dùng server. Nên đo lại cả độ chính xác sau khi đổi.
- Hạ DPI render (thử 200 thay vì 300), bật MKL-DNN, xử lý song song nhiều trang bằng multiprocessing.
- Tệp 1 mất 3,7 s/trang dù không OCR, vì `find_tables()` chạy trên mọi trang. Chỉ nên gọi nó trên trang có vẽ đường kẻ hoặc có mật độ số cao.

### Tăng độ chính xác (quan trọng hơn)
1. **Đo CER/WER** trên các trang scan có nhãn tay. Đây là việc bắt buộc nếu muốn báo cáo có giá trị.
2. **Xoá con dấu đỏ ở mức ảnh trước khi OCR:** lọc màu đỏ theo kênh HSV rồi thay bằng nền trắng. Cách này vừa bỏ được nhiễu vừa giúp đọc được chữ ký/chữ nằm dưới con dấu, tốt hơn lọc rác sau khi OCR.
3. **Dùng model nhận dạng Latin/tiếng Việt** thay cho model đa ngữ có tiếng Trung, hoặc ghép detection của PaddleOCR với **VietOCR** để nhận dạng. Đây là cách phổ biến cho tiếng Việt, và sẽ không còn ký tự Hán rác từ gốc.
4. **Bảng không kẻ viền:** thử module nhận dạng bảng/layout của PaddleOCR 3.x (PP-StructureV3). Hoặc gom cột theo toạ độ x của các con số. BCTC Việt Nam có cấu trúc cố định (Chỉ tiêu | Mã số | Thuyết minh | Số cuối năm | Số đầu năm), nên có thể dùng heuristic theo template này.
5. **Đo bảng bằng TEDS hoặc độ chính xác theo ô** trên bảng scan, và tách riêng bảng số liệu với bảng layout hành chính khi báo cáo.
6. Lưu khung chữ ký CA vào **metadata** (người ký, ngày ký) thay vì xoá hẳn, vì đây là thông tin có ích cho thẩm định.

**Tóm lại:** pipeline phân luồng ổn. Phần OCR và bảng scan thì báo cáo chưa chứng minh được là tốt, và ở đúng ca quan trọng nhất (BCTC scan) thì nó đang thất bại. GPU giúp chạy nhanh hơn, không giúp chạy đúng hơn.