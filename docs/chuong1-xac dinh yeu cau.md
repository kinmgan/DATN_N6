TÊN ĐỀ TÀI: XÂY DỰNG HỆ THỐNG HỖ TRỢ XÁC MINH THÔNG TIN TRONG THẨM ĐỊNH HỒ SƠ VAY DOANH NGHIỆP SỬ DỤNG MÔ HÌNH NGÔN NGỮ LỚN


Ngày nay, đối với sự chuyển dịch trong công tác vận hành của các ngành nghề nói chung và ngành tài chính ngân hàng nói riêng, việc bắt kịp xu hướng và ứng dụng sự phát triển của ngành công nghệ thông tin là một điều tất yếu và đem lại hiệu quả cao đối với tất cả ngành nghề. Lý do này đóng vai trò chính trong việc lựa chọn đề tài thực hiện của nhóm, với mong muốn xây dựng một quy trình tự động giúp ngân hàng ứng dụng vào luồng vận hành giúp giảm tải chi phí thời gian và sức lực lao động để đem lại giá trị hiện hữu cho đối tượng sử dụng bằng cách xây dựng một AI Agent với lõi là mô hình ngôn ngữ lớn LLM như một công cụ hỗ trợ hữu ích. Ở đây, nhóm xác định đối tượng sử dụng là ngân hàng SHB, mục đích ứng dụng là hỗ trợ nhân viên thẩm định giai đoạn thẩm định hồ sơ doanh nghiệp trong việc thay thế các tác vụ lặp lại.Sở dĩ mục đích thay thế giai đoạn thẩm định hồ sơ doanh nghiệp được chọn là hướng đi chính trong phạm vi đồ án của nhóm, là bởi vì việc chuyên viên thẩm định xử lý hồ sơ doanh nghiệp luôn mang tính chu kỳ lặp đi lặp lại và hoàn toàn phụ thuộc vào kinh nghiệm của đương sự trong việc xử lý hồ sơ dựa trên các tiêu chuẩn sẵn có. 
Trong khuôn khổ đồ án này, nhóm tập trung vào thiết kế hệ thống dành cho các tác nhân chính trong hoạt động thẩm định hồ sơ doanh nghiệp tại ngân hàng. Do giới hạn về thời gian và kinh nghiệm , chắc chắn sẽ còn sót những thiếu sót và hạn chế , nhóm kính mong  nhận được sự góp ý của thầy/cô về đề tài để nhóm có thể hoàn thiện hơn.
Đồ án được trình bày thành 4 chương với nội dung cụ thể như sau:
Chương 1. Mô tả, khảo sát và xác định yêu cầu
Chương này giới thiệu bài toán, khảo sát quy trình thẩm định tín dụng doanh nghiệp và xác định phạm vi, yêu cầu chức năng, phi chức năng của hệ thống.
Chương 2. Phân tích hệ thống
Chương này phân tích yêu cầu thông qua các mô hình tác nhân, ca sử dụng, luồng dữ liệu, hoạt động và lớp khái niệm.
Chương 3. Thiết kế
Chương này trình bày thiết kế kiến trúc, các thành phần hệ thống, AI Agent, quy trình số hóa tài liệu, cơ sở dữ liệu và giao diện.
Chương 4. Cài đặt, triển khai và đánh giá
Chương này trình bày kết quả cài đặt, triển khai hệ thống và đánh giá chất lượng Agent, từ đó rút ra ưu điểm và hạn chế của hệ thống.
 
CHƯƠNG 1: MÔ TẢ, KHẢO SÁT VÀ XÁC ĐỊNH YÊU CẦU 
1.1 Mô tả và mục đích hệ thống
Trong hoạt động thẩm định giá trị doanh nghiệp hỗ trợ công tác cấp vốn vay, chuyên viên thẩm định sẽ tiến hành phân tích số liệu dựa trên hồ sơ vay vốn của doanh nghiệp. Kết quả thẩm định sẽ phản ánh liệu hồ sơ vay vốn dành cho doanh nghiệp có đủ điều kiện chấp thuận dựa trên số liệu được cung cấp. Vì vậy đây là giai đoạn thiết yếu trong quá trình xử lí hồ sơ vay vốn, nhưng cũng là giai đoạn mang tính lặp đi lặp lại dựa trên các tiêu chí sẵn có.
Mặt khác, chuyên viên thẩm định cần tra cứu, tổng hợp trên các hệ thống T24, CIC hay các nguồn tài liệu liên quan. Chi phí thời gian được xác định phụ thuộc dựa trên quy mô doanh nghiệp và số tài liệu được cung cấp; giai đoạn này thường được xác định thời gian bỏ ra kéo dài từ vài tuần đến vài tháng. Đồng thời yếu tố minh bạch, chính xác cũng cần được đảm bảo trong khi số lượng thông tin tài chính pháp lí thường lớn và có mối liên hệ phức tạp. Vì vậy mà đây giai đoạn này được xác định thường chiếm phần đa thời lượng trong quá trình xét duyệt hồ sơ. 
Xét thấy, việc xác định tài liệu tham chiếu và tìm kiếm thông tin vẫn cần có sự tham gia của chuyên viên thẩm định, các thao tác tất yếu như chuyển đổi màn hình hay thao tác tìm kiếm sẽ gây ra cảm giác khó chịu và dễ bị lẫn, sót các thông tin then chốt cũng như thông tin bổ trợ.  Lựa chọn nguồn tài liệu cũng như kiểm tra phụ thuộc hoàn toàn vào kinh nghiệm làm việc của chuyên viên, không có công thức cố định, cũng không có chi phí thời gian cố định. Vì vậy việc ứng dụng mô hình ngôn ngữ lớn được xem như công cụ hỗ trợ cần thiết giúp tăng hiệu suất của quy trình mang tính lặp lại và tiêu tốn thời gian. Tuy nhiên, đối với việc đảm bảo tính tuân thủ về quy trình và bảo mật của ngân hàng,việc sử dụng các mô hình ngôn ngữ lớn phổ biến như ChatGPT, Gemini, Claude... là chưa đủ, cần có một khung kiểm soát chặt chẽ và minh bạch hơn để đáp ứng các yêu cầu khắt khe đối với lĩnh vực này.
Nhận thấy các hạn chế trong quy trình làm việc hiện hữu tại giai đoạn thẩm định gây ra khá nhiều bất cập, rủi ro và tiêu tốn nhiều chi phí, nhóm đề xuất một trợ lý AI Agent hỗ trợ giải quyết các vấn đề tồn đọng với các năng lực tiêu biểu như khả năng lập kế hoạch và đối chiếu giữa các nguồn , xác định các thông tin cần thẩm định kèm trích dẫn như một bằng chứng xác đáng. Hệ thống giúp chuyên viên giảm thiểu các thao tác lặp lại với quyền chỉ đọc và chạy nội bộ trong hạ tầng ngân hàng.
Như vậy, các lợi ích của AI Agent dễ dàng được xác định tóm gọn như sau : 
•	Hỗ trợ truy xuất và đối chiếu thông tin 
•	Tuân thủ các quy trình, quy định của ngân hàng và Nhà nước.
•	Hỗ trợ nhân sự cấp quản lí phân bổ hồ sơ tới nhân viên thẩm định
•	Lập kế hoạch điều tra và xác minh theo yêu cầu
•	Rút ngắn chi phí thời gian
1.2 Quy trình nghiệp vụ thực tế
Mục này mô tả công việc thẩm định tín dụng doanh nghiệp từ các cuộc phỏng vấn thực tế
1.2.1 Phương pháp khảo sát
Quy trình được tổng hợp từ ba nguồn. Thứ nhất, phỏng vấn 2 chuyên viên thẩm định tín dụng doanh nghiệp có 2 năm kinh nghiệm, thuộc ngân hàng thương mại SHB được giữ ẩn danh.Thứ hai, tài liệu công khai về hồ sơ vay doanh nghiệp của SHB [19]. Thứ ba, các văn bản pháp luật về hoạt động cho vay, trong đó có Luật Các tổ chức tín dụng năm 2024 [3] và Thông tư số 39/2016/TT-NHNN [1].
Dữ liệu khảo sát cho thấy, quy trình thẩm định được khái quát hóa thành sáu bước, tính từ khi RM phụ trách tiếp nhận yêu cầu vay vốn từ doanh nghiệp đến khi hồ sơ vay vốn được xét duyệt bởi nhân sự có thẩm quyển: (1) tiếp nhận và kiểm tra hồ sơ; (2) thẩm định tư cách pháp lý và quan hệ tín dụng; (3) thẩm định tình hình hoạt động và tài chính; (4) thẩm định phương án vay và nguồn trả nợ; (5) thẩm định tài sản bảo đảm và tổng hợp rủi ro; (6) lập tờ trình và phản biện. 
1.2.2 Xác định các tác nhân tham gia
Thông qua khảo sát, kết quả chi ra rằng người chịu trách nhiệm chính cho quy trình xét duyệt hồ sơ là chuyên viên thẩm định. Họ nhận hồ sơ đã được tổng hợp, tiến hành xác minh thông tin được cung cấp, đánh giá phương án vay và lập tờ trình tín dụng khi đã đủ dữ kiện. Cấp quản lí của phòng thẩm định là người trực tiếp phân bổ hồ sơ đến chuyên viên thẩm định, đồng thời cũng là người nắm rõ các quy trình thẩm định hiện hữu đang được áp dụng với ngân hàng sở tại.
Trước khi hồ sơ tín dụng về doanh nghiệp được thành lập đầy đủ, RM sẽ làm việc trực tiếp với đại diện doanh nghiệp, hướng dẫn thu thập và rà soát sơ bộ tài liệu cần thiết. Hồ sơ sẽ được đẩy lên hệ thống LOS và các hệ thống liên quan như Alfresco ( kho tài liệu DMS ). Chuyên viên thẩm định sẽ xử lí hồ sơ thông qua các hệ thống nêu trên trước khi tờ trình tín dụng cuối cùng được gửi lên. Người phản biện độc lập và cấp có thẩm quyền sẽ xét duyệt hồ sơ vay vốn và ra quyết định. Bộ phận pháp chế, định giá và quản lí rủi ro cũng tham gia tư vấn chuyên môn cho từng phần. 
1.2.3 Quy trình thẩm định hiện tại
Quy trình tương ứng với 6 bước ở mục 1.2.2
 
Hình 1.1 Quy trình tương ứng với 6 bước
Bước 1. Tiếp nhận và kiểm tra hồ sơ
RM tiếp nhận nhu cầu vay, thu thập hồ sơ, tạo đơn vay trên LOS, đồng thời lưu hồ sơ vào DMS – kho tài liệu  nôi bộ. Sau khi được bàn giao hồ sơ, chuyên viên kiểm tra nhanh một lượt các tài liệu để đảm bảo đủ các thông tin cần thiết và khớp giữa các tài liệu ví dụ pháp nhân hay kì báo cáo tài chính. 
Ở bước này chuyên viên sẽ kiểm tra danh sách tài liệu, sau đó tìm kiếm thủ công từng file để trích xuất thông tin. Lần rà soát toàn diện này đảm bảo cấu trúc của bộ hồ sơ đã theo tiêu chuẩn và sẵn sàng để thẩm định, tuy nhiên với số lượng tài liệu nhiều và quy mô doanh nghiệp lớn, việc này tốn thời gian đáng kể vì phải chuyển màn hình liên tục để đi qua một lượt hồ sơ.
Bước 2. Thẩm định tư cách pháp lý và quan hệ tín dụng. 
Chuyên viên đối chiếu tên, mã số thuế và người đại diện giữa đơn vay, đăng ký doanh nghiệp, báo cáo tài chính và dữ liệu tín dụng, rồi kiểm tra nghị quyết và ủy quyền có khớp với khoản vay đề nghị hay không. Tiếp đó, chuyên viên xác định các bên liên quan (công ty mẹ, con, liên kết) và đối chiếu dư nợ giữa báo cáo CIC, hệ thống ngân hàng lõi (T24) và báo cáo tài chính tại cùng một mốc thời gian.
Đây là bước mà cần thu thập thông tin từ nhiều nguồn nhất, chỉ để trả lời một câu hỏi như tổng dư nợ của nhóm khách hàng liên quan, chuyên viên phải chuyển qua lại giữa DMS, LOS, CIC và T24 rồi tự tổng hợp và đưa ra kết luận. Nếu có chênh lệch, chuyên viên lại lặp lại chuỗi hành động này để tìm ra nguyên nhân thực sự hoặc ghi nhận sai sót. 
Bước 3. Thẩm định tình hình hoạt động và tài chính. 
Chuyên viên đánh giá hiệu quả kinh doanh và kiểm tra tính xác thực của hoạt động doanh nghiệp. Nội dung thẩm định bao gồm tìm hiểu ngành nghề, thị trường, hoạt động mua bán, sản xuất và tiêu thụ sản phẩm; phân tích tình hình tài chính qua các chỉ tiêu về tài sản, nợ vay, doanh thu, lợi nhuận và dòng tiền qua các kỳ. Các thông tin trên báo cáo tài chính được đối chiếu với hóa đơn, hợp đồng, tờ khai thuế, giao dịch ngân hàng và chứng từ liên quan. Khi cần thiết, chuyên viên khảo sát trực tiếp cơ sở kinh doanh, kho bãi và nhà xưởng để xác minh tình hình hoạt động thực tế.. 
Ở bước này chuyên viên phải làm việc nhiều với báo cáo tài chính và các con số. Khó khăn ở khâu này là mối quan hệ giữa các công ty mẹ và công ty con dẫn đến số liệu dễ lệch giữa các kì, đơn vị hoặc nhầm số hợp nhất với số riêng lẻ, chênh lệch giữa các nguồn dễ bị bỏ sót. Các dấu hiệu bất thường trong hoạt động kinh doanh cần được điều tra, chuyên viên phải thu thập thêm hợp đồng, sao kê ngân hàng và chứng từ liên quan để đối chiếu, xác minh.
Bước 4. Thẩm định phương án vay và nguồn trả nợ.
Chuyên viên kiểm tra mục đích vay và nhu cầu vốn có chứng từ chứng minh hay không. Tùy vào loại khoản vay, với vốn lưu động sẽ phải xác minh về nhu cầu mua hàng, tồn kho, hạn mức,..., với dự án thì phải đánh giá tổng mức đầu tư với chứng từ đầu tư, tiến độ, doanh thu,... Chuyên viên dựng lịch dòng tiền theo kỳ để xem doanh nghiệp có trả được nợ đúng hạn không. 
Khó khăn của bước này là cần xác minh liệu thông tin mà doanh nghiệp vay vốn cung cấp có chính xác hay không. Thực hiện thẩm định ở khâu này phải nhìn phương án trên giả định về tương lai dẫn đến dễ bỏ sót các chi tiết, vì vậy phụ thuộc rất nhiều vào kinh nghiệm thực tế của chuyên viên để có đánh giá phù hợp với tình hình thực tế nhất.
Bước 5. Thẩm định tài sản bảo đảm và tổng hợp rủi ro. 
Sau khi bộ phận định giá và pháp chế cung cấp kết quả định giá và ý kiến pháp lý về tài sản, chuyên viên ghi nhận, đối chiếu giá do khách hàng đưa ra và giá thẩm định. Tổng hợp lại từ các bước trước, chuyên viên đưa các rủi ro về cùng một mốc thời gian, kiểm tra dữ liệu đầu vào của xếp hạng tín dụng nội bộ, giới hạn cấp tín dụng đối với một khách hàng và nhóm khách hàng liên quan, nhóm khách hàng ưu tiên mũi nhọn của ngân hàng và các vấn đề phòng, chống rửa tiền. 
Khó khăn của bước này nằm ở việc đối chiếu thông tin từ nhiều nguồn và đảm bảo các kết luận thẩm định thống nhất với nhau. Chuyên viên phải kiểm tra tình trạng pháp lý, giá trị tài sản bảo đảm, đồng thời rà soát và xử lý những nhận định mâu thuẫn giữa các bước trước. Ngoài ra, việc đánh giá còn phụ thuộc vào chính sách nội bộ của từng ngân hàng và từng thời kỳ.
Bước 6. Lập tờ trình và phản biện. 
Chuyên viên viết tờ trình, trong đó mỗi con số và nhận định phải kèm nguồn. Người phản biện chất vấn tờ trình, nếu cần làm rõ, chuyên viên quay lại bước liên quan để bổ sung nguồn tài liệu tham chiếu và sửa các phần chịu ảnh hưởng, trước khi trình cấp có thẩm quyền quyết định.
Ở bước này, hồ sơ, tài liệu và các chứng cứ, công cụ mà chuyên viên sử dụng phải được lưu lại để có thể tiếp tục thẩm định lại. Khó khăn nằm ở bước truy vết ngược lại khi mà giấy làm việc nằm rải rác ở Excel, Word,... Nếu muốn chuyển giao hoặc làm việc cùng với người khác thì khó để sử dụng lại các chứng cứ này.
Cuối cùng, quy trình thẩm định yêu cầu các bước phức tạp khác nhau. Ở các bước, khi thấy tài liệu thiếu thông tin hoặc mâu thuẫn, chuyên viên phải làm rõ bằng cách liên hệ các bên ví dụ gửi yêu cầu cho RM để bổ sung tài liệu. Sau khi nộp tờ trình, hồ sơ vẫn có thể bị mở lại để chuyên viên bổ sung, giải trình hoặc chỉnh sửa nếu các bộ phận có thẩm quyền yêu cầu.
1.3 Giải pháp hiện có và vấn đề đặt ra
Một số ngân hàng đã đưa AI tạo sinh vào thẩm định tín dụng doanh nghiệp. Shinhan Bank công bố vận hành từ tháng 3/2026 một hệ thống tự động phân tích thông tin doanh nghiệp và hỗ trợ soạn tờ trình thẩm định [14]. Hệ thống PASS của NH NongHyup Bank hỗ trợ thẩm định sơ bộ, tự động lập báo cáo thẩm định giảm tải công việc cán bộ thẩm định [13]. Tại Việt Nam, VietinBank phát triển trợ lý nội bộ Genie trả lời các truy vấn về hơn 500 chỉ tiêu tài chính [20].
Các nguồn công khai về những hệ thống trên chủ yếu mô tả chức năng ở mức sản phẩm, không nêu chi tiết thiết kế kỹ thuật [13], [14], [20]. Thẩm định hồ sơ vay doanh nghiệp có yêu cầu riêng: có các quy trình xác định, số liệu phải đối chiếu nhiều nguồn, phải phát hiện được các rủi ro và mâu thuẫn, phải kiểm chứng được độ tin cậy của các kết luận. Do đó, một kiến trúc có thể đáp ứng trọn vẹn các yêu cầu này vẫn là bài toán còn nhiều thách thức. 
 Đồ án xây dựng khung vận hành tương ứng với quy trình thẩm định tín dụng thực tế, bao gồm việc định nghĩa các quy tắc, quy trình, ràng buộc và các tiêu chuẩn xuyên suốt quá trình từ lúc yêu cầu xác minh cho đến nhận được kết luận. LLM lúc này đóng vai trò là bộ phận hiểu ngôn ngữ, đưa ra quyết định một cách linh hoạt và hoàn toàn có thể thay đổi, không ảnh hưởng đến tính đúng đắn của quy trình nghiệp vụ 
Hướng thiết kế này phù hợp với định hướng quản lý. Dự thảo thông tư của Ngân hàng Nhà nước về triển khai AI trong ngành ngân hàng, dự kiến ban hành trong năm 2026, yêu cầu cần có trách nhiệm của con người trong giám sát, lưu vết hoạt động AI và duy trì trách nhiệm của tổ chức tín dụng đối với hệ thống AI được triển khai [12]. Vì vậy, nhóm cũng xác định năng lực của agent phải có khả năng kiểm toán, truy vết các thao tác. 
Cuối cùng, nhóm định hướng tới một hệ thống không chỉ khai thác năng lực của LLM mà còn đảm bảo tính kiểm soát, minh bạch và khả năng giải trình trong toàn bộ quy trình nghiệp vụ. 
1.4 Xác định phạm vi hệ thống
Nhóm xác định rõ yêu cầu và phạm vi của hệ thống; phân biệt các giai đoạn cần sự tham gia của con người ra khỏi các yêu cầu chức năng của agent. Việc phân tách phạm vi chịu trách nhiệm của agent được xác định bao gồm truy xuất tài liệu, tra cứu thông tin , đối chiếu và đưa ra kết luận dựa trên nguồn mà không bịa đặt thông tin, lưu vết thao tác. Đối với các giai đoạn cần có PIC (Person in Charge) , hệ thống sẽ là công cụ hỗ trợ đưa ra quyết định, PIC sẽ là người có thẩm quyền và trách nhiệm pháp lý hoặc chuyên môn độc lập không thể thay thế.
1.4.1 Trong phạm vi
Đối tượng sử dụng 
Hệ thống phục vụ hai nhóm người dùng: chuyên viên thẩm định tín dụng doanh nghiệp (người dùng chính) và quản trị viên (trưởng phòng).
Đối tượng áp dụng
Hệ thống áp dụng cho hồ sơ vay của khách hàng doanh nghiệp đã được RM khởi tạo trên LOS, có tài liệu lưu trên DMS và đã được giao cho chuyên viên thẩm định.
Chức năng
Dành cho chuyên viên thẩm định
•	Tổng hợp và đánh giá sơ bộ hồ sơ: Sau khi nhận hồ sơ từ RM và LOS, hệ thống tự động lập danh mục tài liệu và rà soát nhanh các thông tin cơ bản, giúp chuyên viên nắm được tổng quan hồ sơ (tương ứng Bước 1 tại mục 1.2.3).
•	Xác minh và điều tra thông tin có trích nguồn: Hệ thống tiếp nhận câu hỏi của chuyên viên, tự lập kế hoạch điều tra và trả về kết luận kèm bằng chứng, trích dẫn nguồn rõ ràng.
•	Soạn thảo trang thẩm định trực tiếp: Chuyên viên ghi chú và chỉnh sửa ngay trên trang thẩm định, không cần chuyển sang Word hay công cụ ghi chú khác.
•	Tra cứu trực tiếp từ DMS và hệ thống ngoài: Khi không làm việc với agent, chuyên viên vẫn có thể chủ động tra cứu thủ công trên DMS và các hệ thống liên quan.
Dành cho quản trị viên
•	Quản lý hồ sơ và văn bản, các nhật kí kiểm toán: Phân công hồ sơ vay cho chuyên viên; quản lý các quy định nội bộ của ngân hàng và văn bản pháp luật của Nhà nước áp dụng cho quy trình thẩm định; truy vết thao tác.
•	Quản lý mẫu thẩm định: tạo và điều chỉnh mẫu thẩm định theo ngân hàng áp dụng
•	Theo dõi sức khỏe của AI Agent: tổng hợp và theo dõi chỉ số của các lượt tương tác giữa con người và Agent
Dữ liệu và tích hợp: Hệ thống đọc dữ liệu từ LOS, DMS, CIC và T24 với quyền chỉ đọc. Trong phạm vi đồ án, các hệ thống này được giả lập theo cấu trúc dữ liệu thật; tài liệu doanh nghiệp lấy từ nguồn công khai.



Ràng buộc. Hệ thống phải tuân theo các ràng buộc sau:
•	Chạy trong hạ tầng của ngân hàng nếu có thể, trong trường hợp sử dụng các nền tảng AI bên ngoài, bắt buộc sử dụng gói Enterprise đi kèm cam kết bảo mật.
•	Mô hình ngôn ngữ lớn thay được qua cấu hình.
•	Chỉ có quyền đọc với các hệ thống nguồn.
•	Mọi truy cập được phân quyền theo vai trò và hồ sơ được giao; mọi thao tác của người dùng và hệ thống được ghi vào nhật ký chỉ thêm dòng.
1.4.2 Ngoài phạm vi
Xác định những tác vụ nằm ngoài phạm vi xử lí của mô hình ngôn ngữ lớn, yêu cầu có sự  tham gia và chịu trách nhiệm của con người
Bảng 1.1 Những việc nằm ngoài phạm vi hệ thống
Ngoài phạm vi	Lý do
Kiến nghị và quyết định cấp tín dụng	Thuộc thẩm quyền theo phân cấp của ngân hàng; trách nhiệm pháp lý thuộc về con người
Viết tờ trình tín dụng hoàn chỉnh	Tờ trình là đề xuất mang chữ ký và trách nhiệm của chuyên viên; hệ thống chỉ cung cấp kết luận xác minh và giấy làm việc làm đầu vào
Định giá tài sản bảo đảm, ý kiến pháp chế, xếp hạng tín dụng, kiểm tra giới hạn cấp tín dụng	Là chức năng của bộ phận chuyên trách; khi không có mô hình và quy định nội bộ, hệ thống không tự đặt ngưỡng đánh giá
Phần việc RM tiếp nhận khách hàng ở bước 1 và các bước sau phê duyệt (giải ngân, giám sát khoản vay)	Không thuộc công việc thẩm định của chuyên viên
Ghi hoặc sửa dữ liệu ở các hệ thống nguồn	Giữ nguyên dữ liệu gốc của ngân hàng và giảm rủi ro an ninh
Kết nối với hệ thống thật của một ngân hàng cụ thể	Đồ án không có quyền truy cập; thiết kế cho phép thay nguồn giả lập bằng nguồn thật về sau
Khảo sát thực địa, làm việc trực tiếp với doanh nghiệp	Cần người có mặt và chịu trách nhiệm về kết quả; hệ thống chỉ dùng chứng cứ đã có trong hồ sơ và các nguồn dữ liệu
Tra cứu đăng ký biện pháp bảo đảm ở hệ thống bên ngoài ngân hàng	Không thuộc các nguồn dữ liệu của đồ án; chuyên viên đưa kết quả tra cứu vào hồ sơ để hệ thống đối chiếu

1.5 Xác định yêu cầu
Yêu cầu của hệ thống đến từ ba nguồn: 
•	Các khó khăn của người dùng nêu ở mục 1.2.3, 
•	Quy định pháp luật về hoạt động cho vay và bảo vệ dữ liệu của ngân hàng 
•	Yêu cầu an ninh của ngân hàng.
1.5.1 Yêu cầu chức năng
Quản trị viên bấm xử lý một hồ sơ mới; hồ sơ chuyển sang trạng thái đang chuẩn bị rồi sẵn sàng, lúc đó trang thẩm định đã có các khối điền sẵn. Chuyên viên được phân công mở workspace, rà và sửa các khối, rồi đặt từng vấn đề cần xác minh; Hệ thống chịu trách nhiệm tìm kiếm, xác minh dữ liệu và trả về kết luận có bằng chứng ở bước cuối cùng, chuyên viên kiểm lại và quyết định dùng kết luận đó như thế nào.
Hình 1.2 trình bày yêu cầu chức năng bằng lược đồ swimlane theo quy trình tương lai, nhìn từ phía người dùng
 
Hình 1.2 Swimlane yêu cầu chức năng của hệ thống

Bảng 1.2 mô tả chi tiết từng yêu cầu theo nhóm. Cột "Xuất phát từ" cho biết yêu cầu giải quyết khó khăn ở bước nào của quy trình hiện tại (mục 1.2.3).
Bảng 1.2 Yêu cầu chức năng hệ thống
Mã	Yêu cầu	Xuất phát từ
G1	Điều tra và kết luận xác minh	
FR-1.1	Chuyên viên cần đặt một câu hỏi xác minh bằng ngôn ngữ tự nhiên trong workspace của hồ sơ, để không phải tự chọn và mở từng nguồn	Bước 2
FR-1.2	Chuyên viên cần hệ thống tự lập kế hoạch điều tra và tra cứu các nguồn liên quan (tài liệu hồ sơ, CIC, T24, văn bản quy định), để có đủ dữ kiện cho câu hỏi	Bước 2, 4
FR-1.3	Chuyên viên cần hệ thống đối chiếu số liệu giữa các nguồn theo cùng kỳ, pháp nhân và đơn vị, chỉ ra chênh lệch hoặc mâu thuẫn khi tìm kiếm trong các nguồn tài liệu tin cậy tránh gây rasai lệch	Bước 2, 3, 5
FR-1.4	Mọi phép tính phải được thực hiện bằng công cụ tính toán, để con số trong kết luận chính xác và chuyên viên có thể tự kiểm chứng.	Bước 3, 4
FR-1.5	Kết luận trả về của mô hình ngôn ngữ lớn cần đính kèm trạng thái đủ hoặc chưa đủ căn cứ và ghi chú suy luận, để người dùng có thể quyết định mức tin cậy của kết luận.	Bước 4; chung mọi bước
FR-1.6	Chuyên viên cần đối ứng giữa các tài liệu tham chiếu được đính kèm trong phản hồi trước khi quyết định tin cậy sử dụng kết quả này.	Bước 6
FR-1.7	Chuyên viên cần nắm rõ tiến trình hiện tại mô hình đang xử lí ở giai đoạn nào,  biết hệ thống đang làm gì trong một tác vụ dài và giúp dừng khi cần.	Bước 4
FR-1.8	Chuyên viên cần được thông báo rằng khi nào nguồn tài liệu tham chiếu được bảo mật hoặc nằm ngoài phạm vi trách nhiệm xử lí nhằm mục đích tránh hiểu nhầm về việc thiếu dữ liệu không gây ra sai sót trong kết luận	Chung mọi bước
G2	Giấy làm việc thẩm định theo khối	
FR-2.1	Chuyên viên thẩm định cận nhận được mẫu thẩm định đã bao gồm các khối nội dung được điền tự động theo mẫu kèm tài liệu tham chiếu ngay khi hồ sơ sẵn sàng , tránh phải hỏi lại các thông tin bắt buộc.	Bước 1, 6
FR-2.2	Chuyên viên hiệu chỉnh kết quả các khối kèm theo chỉ dẫn cho AI hoặc vô hiệu hóa các trường do AI điền sai rồi tự điền lại, mỗi nội dung đều cần kiểm chứng do nhân viên thẩm định là người chịu trách nhiệm chính nếu xảy ra sai sót	Bước 6
FR-2.3	Các chuyên viên cần cùng làm chung một mẫu kết quả thẩm định, lưu và gộp bản theo khối, xem lại lịch sử phiên bản để dễ dàng truy vết	Bước 6
G3	Số hóa tài liệu	
FR-3.1	Hệ thống cần số hoá tài liệu dạng ảnh và cho chuyên viên đối chiếu kết quả với bản gốc, để mọi tài liệu trong hồ sơ đều đọc và trích dẫn được	Ràng buộc kiến trúc
G4	Tra cứu trực tiếp	
FR-4.1	Chuyên viên cần xác minh trực tiếp tính chính xác của tài liệu trong DMS và dữ liệu CIC, T24 mà không qua agent một thông tin cụ thể	Bước 2
G5	Tiếp nhận và phân công hồ sơ	
FR-5.1	Quản trị viên cần xem danh sách hồ sơ mới từ LOS và bấm xử lý một hồ sơ để hệ thống tạo workspace, chuẩn bị tài liệu và sinh trang thẩm định, đồng thời theo dõi được hồ sơ đang chuẩn bị hay đã sẵn sàng, để chuyên viên nhận hồ sơ khi mọi thứ đã sẵn	Ràng buộc phân quyền
FR-5.2	Quản trị viên cần phân công và hủy phân công chuyên viên cho từng hồ sơ, để chỉ người được giao mới truy cập được	Ràng buộc phân quyền
FR-5.3	Quản trị viên cần đóng hồ sơ khi hoàn tất, để chuyên viên không còn truy cập nhưng dữ liệu và nhật ký vẫn được giữ nguyên	Ràng buộc phân quyền
G6	Kho văn bản quy định	
FR-6.1	Quản trị viên cần thêm, sửa, ngưng hiệu lực văn bản quy định và khai báo ngày hiệu lực, để kết luận chỉ dựa trên văn bản còn hiệu lực	Bước 5
G7	Nhật ký kiểm toán	
FR-7.1	Quản trị viên cần xem và lọc nhật ký mọi thao tác của người dùng và agent theo hồ sơ, người, loại thao tác, để chứng minh được ai đã tra gì, khi nào	Bước 2
G8	Lưu và đánh giá câu trả lời	
FR-8.1	Chuyên viên cần lưu câu trả lời quan trọng và đánh giá chất lượng kèm lý do, để tìm lại nhanh và góp phần cải thiện hệ thống	Bước 6
G9	Truy cập	
FR-9.1	Người dùng cần đăng nhập và chỉ thấy chức năng, hồ sơ theo vai trò và phân công của mình, đễ dữ liệu hồ sơ được bảo mật theo người và vai trò được giao.	Ràng buộc an ninh


1.5.2 Yêu cầu phi chức năng
Yêu cầu phi chức năng được xếp theo mức cần thiết đối với nghiệp vụ thẩm định. Hai nhóm đứng đầu, độ tin cậy của kết luận và bảo mật, là điều kiện để ngân hàng có thể dùng hệ thống; các nhóm sau bảo đảm hệ thống dùng được hằng ngày. Chất lượng kết luận được đo và báo cáo ở chương thực nghiệm.
Bảng 1.3 Yêu cầu phi chức năng
Mã	Thuộc tính	Yêu cầu	Lý do
NFR-01	Độ tin cậy của kết luận	Mọi trích dẫn phải tham chiếu tới tài liệu hoặc bản ghi có thật trong hồ sơ; không đưa ra con số chưa được tính bằng công cụ; khi thiếu căn cứ phải nói rõ thay vì tự suy diễn	Một kết luận sai hoặc nguồn không có thật có thể làm sai lệch kết luận và gây thiệt hại đối với ngân hàng cũng như ảnh hưởng đến người chịu trách nhiệm pháp lý
NFR-02	Bảo mật và tuân thủ	Chỉ đọc với mọi hệ thống nguồn; kiểm tra quyền theo vai trò và workspace ở mọi yêu cầu truy cập; hồ sơ đã đóng không còn truy cập; dữ liệu không rời hạ tầng ngân hàng; thông tin cá nhân được che trong log	Dữ liệu khách hàng và dữ liệu CIC thuộc diện bảo mật; Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 [4]
NFR-03	Khả năng kiểm toán	Nhật ký thao tác chỉ được thêm dòng, không được sửa hoặc xóa sau khi ghi	Ngân hàng phải chứng minh được ai tra cứu gì, khi nào
NFR-04	Hiệu năng	Thao tác thông thường phản hồi trong p95 ≤ 20 giây; sau khi gửi câu hỏi, tiến trình điều tra bắt đầu hiển thị trong ≤ 2 giây; mỗi lượt điều tra có giới hạn số bước và thời gian, khi vượt giới hạn phải dừng an toàn và tổng hợp trên bằng chứng đã có	Điều tra là tác vụ dài; người dùng cần thấy tiến trình thay vì chờ không biết kết quả
NFR-05	Khả dụng	Khi một nguồn dữ liệu không phản hồi, các chức năng không phụ thuộc nguồn đó vẫn hoạt động và kết luận ghi rõ nguồn không truy cập được; các thành phần chính có kiểm tra trạng thái	Một hệ thống nguồn gặp sự cố không được làm dừng công việc của chuyên viên
NFR-06	Tính dễ dùng	Chuyên viên mở được nguồn của một trích dẫn bằng một thao tác, tới đúng trang hoặc bản ghi	Chuyên viên phải kiểm nguồn trước khi đưa con số vào tờ trình
NFR-07	Khả năng mở rộng	Bổ sung nguồn dữ liệu mới mà không sửa logic nghiệp vụ; thay mô hình AI qua cấu hình	Mỗi ngân hàng có hệ thống và lựa chọn mô hình riêng
1.6 Giả định và phụ thuộc
Các yêu cầu ở mục 1.5 chỉ đúng khi một số điều kiện về môi trường ngân hàng và dữ liệu được thỏa mãn. Mục này tách hai loại điều kiện đó: giả định là điều nhóm tin là đúng nhưng chưa kiểm chứng đầy đủ, còn phụ thuộc là thứ hệ thống cần có từ bên ngoài để chạy được.
1.6.1 Giả định
•	Câu hỏi xác minh: Mỗi câu hỏi của chuyên viên có thể được giải quyết thông qua bằng chứng trong hồ sơ hoặc dữ liệu từ các hệ thống nguồn. Nhóm đã phỏng vấn chuyên viên để thu thập câu hỏi thực tế và phân biệt nội dung xác minh với các quyết định tín dụng cần con người thực hiện.
•	Quyền truy cập dữ liệu: Ngân hàng cho phép hệ thống truy cập chỉ đọc và lưu trữ tài liệu, kết quả tra cứu trong phạm vi hồ sơ. Nhóm sẽ xác nhận điều kiện này với bộ phận CNTT và sử dụng dữ liệu mô phỏng trong phạm vi đồ án.
•	Hạ tầng phần cứng: Máy chủ có đủ năng lực vận hành mô hình ngôn ngữ tự triển khai theo yêu cầu hiệu năng. Nhóm sẽ kiểm thử trên cấu hình phần cứng giả định và thiết kế cho phép thay đổi mô hình.
•	Chất lượng tài liệu: Tài liệu quét có chất lượng đủ để nhận dạng và trích xuất thông tin. Hệ thống sẽ hiển thị độ tin cậy OCR(Optical Character Recognition) và cho phép chuyên viên kiểm tra, chỉnh sửa kết quả.
•	Tính đại diện của dữ liệu mô phỏng: Dữ liệu CIC, T24 và LOS trong đồ án phản ánh tương đối sát cấu trúc dữ liệu thực tế. Nhóm đã xây dựng dữ liệu theo mẫu thực tế và tham khảo ý kiến chuyên viên nghiệp vụ.
1.6.2 Phụ thuộc
•	Hệ thống quản lý khoản vay LOS: Cung cấp danh sách hồ sơ, thông tin khách hàng, khoản vay và phân công chuyên viên. Nếu không kết nối được, chuyên viên phải nhập thông tin hồ sơ thủ công.
•	Kho tài liệu DMS/ECM: Cung cấp tài liệu gốc để hệ thống xử lý và trích dẫn. Nếu không có kết nối, chuyên viên có thể tải tài liệu trực tiếp lên hệ thống.
•	CIC và hệ thống ngân hàng lõi T24: Cung cấp lịch sử tín dụng, dư nợ và giao dịch tài khoản. Nếu thiếu dữ liệu, hệ thống ghi nhận chưa đủ bằng chứng và chỉ rõ nguồn cần bổ sung.
•	Máy chủ mô hình ngôn ngữ và dịch vụ OCR: Cung cấp khả năng xử lý, suy luận và nhận dạng tài liệu. Nếu các dịch vụ này không khả dụng, hệ thống không thể thực hiện xác minh tự động.
•	Kho văn bản pháp quy và bộ phận cập nhật: Cung cấp văn bản pháp luật còn hiệu lực và quy định nội bộ của ngân hàng. Nếu dữ liệu không được cập nhật, hệ thống có nguy cơ sử dụng quy định đã hết hiệu lực.
Về căn cứ pháp lý, hệ thống sử dụng Luật Các tổ chức tín dụng năm 2024 [3] và Thông tư 39/2016/TT-NHNN [1] làm căn cứ chính. Luật Các tổ chức tín dụng năm 2010 [2] chỉ được sử dụng để đối chiếu các hồ sơ phát sinh trước thời điểm luật mới có hiệu lực. Danh sách doanh nghiệp sử dụng trong thử nghiệm được trình bày tại chương thử nghiệm và đánh giá.
