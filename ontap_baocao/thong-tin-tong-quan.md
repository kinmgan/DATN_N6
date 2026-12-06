Hội đồng: 
 cô Vân Anh: hỏi code, kỹ thuật
 cô Ngọc: hỏi phân tích thiết kế: đều phải có căn cứ cho mọi loại biểu đồ đã chọn và đã vẽ, cô dạy cả đảm bảo chất lượng phần mềm nữa nên phần test của mình đã có thì phải đầu tư hơn nữa. Cô kỹ tính đánh giá báo cáo vô cùng
 thầy Quảng: pttk gắt như cô Ngọc, nghiệp vụ, hướng mở rộng, ứng dụng thực tế - phải có thứ đảm bảo cho hệ thống của mình, nó có khả năng chạy thực tế chứ khphai đồ án

Còn các vấn đề sau:

app/
 Giao diện thiếu thẩm mỹ và không bật chức năng. cần bật phần OCR lên, thêm một tab dành riêng cho con bot đó nữa. ->sửa trong 1 ngày được. Thiếu tư duy giao diện chỉ làm đủ chức năng => sửa nghiêm túc một chút vì giao diện là thứ đập vào mắt mà.

deploy: thứ 7 đến thứ 2 phải có kết quả.

eval và tổng kết lại - bao gồm bao quát cả các thể loại test. sau khi đóng toàn bộ app. thứ 3,4

phân tích thiết kế/
 có lời giải thích cho toàn bộ biểu đồ, không phải là giải thích biểu đồ đó, mà phải biết dựa vào đâu, căn cứ nào, trường phái nào để lựa chọn. tại sao vẽ X mà không vẽ Y, vẽ như này chẳng để làm gì,... => phải có một cái nhìn 
 tổng quan hơn nữa về ứng dụng chứ không phải từng biểu đồ

nghiệp vụ/ - nên giải quyết phần căn cứ trong cuối tuần này, mai tôi đi book người lạ vậy. 
 cho dù đã eval nhưng không ai đảm bảo được hệ thống thực sự giải quyết được vấn đề của người dùng
 các thiết kế của hệ thống có khớp với ngân hàng thực tế: ví dụ giới hạn bắn request vào CIC/T24, hệ thống đang dùng cache, rồi vấn đề về masking và pii -> có giải quyết 1 phần
 cần book một buổi trao đổi thực tế với người dùng thực sự: nếu không mọi lập luận đều là vô nghĩa.
 hệ thống giải quyết được các dạng câu hỏi thế nào, thực ra là câu nào cũng hỏi được, nhưng quy mô câu hỏi nên ra sao. Chính mình phải biết các dạng câu hỏi cần trả lời trong thẩm định tín dụng - mình biết nghiệp vụ nhưng chưa thực sự hiểu.
 Nếu đi vào hoạt động thực tế, chi phí để duy trì hệ thống là bao nhiêu, chịu tải thế nào. bao nhiêu câu hỏi, bao nhiêu người dùng. còn vấn đề xử lý tải thì cần kiến thức devops
Nếu đi vào hoạt động thực tế, các tiêu chuẩn bảo mật cần tuân thủ thế nào, có sẵn hạ tầng và khả năng cho hệ thống của mình được cài đăt không. Theo tìm hiểu là có, nên tôi mới làm. nhưng cần tổng hợp và làm rõ hơn.
 Nếu thực tế hệ thống này được đưa vào hoạt động, làm sao để đảm bảo hệ thống tốt lên trong tương lai. Hiện tại có thu thập feedback của người dùng, nhưng mà dùng thế nào, làm sao để cải thiện kết quả. Hiện tại chỉ có thể cải thiện bằng prompt. hướng mở rộng và xử lý thực tế nếu hệ thống được cài đặt

kỹ thuật/
 Tại sao không fine tune mà lại RAG
 Các câu hỏi có trả lời được trong 1 round không. sao phải dùng agent
 Các vấn đề sẽ hỏi: 
 luồng bất đồng bộ và khả năng phục hồi
 vấn đề connect đến llm, bị dừng thì làm sao, có checkpoint không, chạy tiếp được không
 Đánh giá cần bóc tách được các tầng
 1. khả năng OCR(code),
 2. khả năng truy xuất(code), 
 3. khả năng suy luận (prompt, skill, knowledge)
 chi phí, thời gian cho toàn bộ cái app này - phần eval, có số liệu chính xác, cách chấm điểm thế nào
 KV cache, hệ thống có lựa chọn sử dụng để giảm chi phí.