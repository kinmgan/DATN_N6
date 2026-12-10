---
doc_id: M04_Playbook_PhuongAnKD_va_DongTien
title: "Playbook Thẩm định Phương án Kinh doanh, Nhu cầu Vốn & Nguồn Trả nợ"
authority_level: METHODOLOGY
pillar:
  - BUSINESS_PLAN
  - FINANCIAL
stages:
  - S5
  - S7
  - S8
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - L01_TT39_cho_vay
  - P01_DemoBank_Credit_Policy
---

# M04 — Playbook Thẩm định Phương án KD, Nhu cầu Vốn & Dòng tiền (S5, S7, S8)

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Tài liệu này chuẩn hóa khung đánh giá mô hình kinh doanh, công thức xác định nhu cầu vốn vay, phương pháp dựng dòng tiền trả nợ và kịch bản Stress Test. Mọi điều kiện pháp lý về mục đích vay tham chiếu `L01_TT39_cho_vay` (Điều 7, Điều 8); các ngưỡng tỷ lệ vốn đối ứng, kỳ hạn và thông số Stress Test áp dụng theo `P01_DemoBank_Credit_Policy` (§5.2, §6).

---

## 1. Thẩm định mô hình kinh doanh & tính thực tế đầu vào / đầu ra (S5)

Mục tiêu của giai đoạn `S5` là kiểm chứng câu chuyện kinh doanh của khách hàng (`B01`, `B03`) bằng chứng từ giao dịch thật (`B02`, `B05`) và thực địa (`X04`), trước khi đặt bút tính nhu cầu vốn.

### 1.1. Dựng chu kỳ vận hành thực tế (`Operating Cycle Mapping`)
Analyst / Agent phải mô tả rõ đường đi vật chất và tiền tệ của doanh nghiệp qua 5 mắt xích:
1. **Mua đầu vào:** Nguồn cung trong nước hay nhập khẩu? Phương thức thanh toán cho nhà cung cấp (ứng trước, COD, trả chậm bao nhiêu ngày, mở L/C)? Biến động giá nguyên liệu đầu vào có chuyển được sang giá bán đầu ra không?
2. **Sản xuất / Lưu kho:** Thời gian sản xuất một lô hàng hoặc lưu kho bình quân (`DIO`)? Định mức hao hụt, tính mùa vụ tích trữ nguyên liệu.
3. **Bán hàng & Nghiệm thu:** Bán đứt qua nhà phân phối, bán lẻ thu tiền ngay hay thi công nghiệm thu theo giai đoạn? Điều kiện giao hàng và thời điểm chuyển giao rủi ro/xuất hóa đơn.
4. **Phải thu & Thu tiền:** Kỳ hạn thanh toán trên hợp đồng vs thời gian khách hàng thực trả (`DSO`)? Phương thức thu tiền (chuyển khoản về ngân hàng nào, tiền mặt, bù trừ công nợ)?
5. **Đối chiếu tính hợp lý:** Chu kỳ trên lời kể của khách hàng phải khớp với `DSO`, `DIO`, `DPO` tính từ BCTC lịch sử tại `M03 §2.3`. Nếu khách hàng khai chu kỳ thu tiền 30 ngày nhưng `DSO` thực tế trên BCTC là 110 ngày → phải chất vấn và dùng dữ liệu lịch sử/chứng từ để hiệu chỉnh giả định.

### 1.2. Đánh giá rủi ro tập trung đối tác & chất lượng hợp đồng (`B02`)
- **Rủi ro tập trung đầu vào / đầu ra:** Lập bảng Top 3–5 khách hàng và Top 3–5 nhà cung cấp lớn nhất (tên đối tác, MST, tỷ trọng % doanh thu/mua hàng, thời gian hợp tác, quan hệ liên quan nếu có). Nếu 1 khách hàng chiếm `> 30–40%` doanh thu, cần đánh giá điều gì xảy ra nếu đối tác đó cắt đơn hoặc chậm thanh toán.
- **Phân biệt cấp độ cam kết pháp lý của hợp đồng đầu ra:**
  - **Hợp đồng nguyên tắc / Hợp đồng khung / Biên bản ghi nhớ (MOU):** Chỉ quy định điều khoản chung, **không cam kết sản lượng mua tối thiểu và đơn giá chắc chắn** → *không đủ làm chứng cứ độc lập chứng minh doanh thu chắc chắn* khi xét tăng trưởng đột biến (`P01 · POL-NED-003`), phải kèm Đơn đặt hàng (PO)/Phụ lục triển khai cụ thể hoặc lịch sử đặt hàng lặp lại qua các kỳ trước.
  - **Hợp đồng kinh tế / PO cụ thể / Hợp đồng trúng thầu:** Kiểm tra hiệu lực chữ ký, giá trị, tiến độ giao hàng, điều khoản phạt/tạm ứng/bảo hành và uy tín thanh toán của bên mua.
- **Nguyên tắc tam giác kiểm chứng (Tuyệt đối không đánh đồng 3 khái niệm):**
  $$\text{Đơn hàng / Hợp đồng đã ký} \neq \text{Doanh thu đã nghiệm thu ghi nhận} \neq \text{Tiền đã thực thu vào tài khoản}$$

### 1.3. Kiểm tra năng lực thực hiện thực tế (`B01`, `B05`, `X04`)
- Đối chiếu quy mô đơn hàng/kế hoạch sản xuất với **năng lực vật chất hiện có** trên Biên bản khảo sát thực địa (`X04`) và danh mục TSCĐ (`F01`): diện tích nhà xưởng, kho bãi, công suất dây chuyền máy móc, số lượng nhân sự/đội ngũ kỹ sư, chứng chỉ năng lực thi công (`B05`), giấy phép ngành (`L04`).
- Nếu kho bãi trống rỗng, máy móc ngừng hoạt động hoặc công suất tối đa thấp hơn nhiều so với sản lượng kế hoạch mà không có phương án thuê gia công/đầu tư mở rộng khả thi → bác bỏ giả định sản lượng kế hoạch.

---

## 2. Công thức xác định nhu cầu vốn & kiểm tra vốn đối ứng (S7)

### 2.0. Bước cổng kiểm soát mục đích vay (Trước mọi phép tính nhu cầu vốn)
1. Kiểm tra mục đích vay hợp pháp theo Điều 7 và **không vi phạm các nhu cầu vốn không được cho vay tại Điều 8 `L01_TT39_cho_vay`** (`P01 · POL-PUR-001` — KO).
2. Không tài trợ bù đắp chi phí/hóa đơn VLĐ đã thanh toán quá **6 tháng** trước ngày giải ngân, không cho vay góp vốn/mua cổ phần hoặc cho vay lại bên thứ ba (`P01 · POL-PUR-002` — KO).
3. Nếu danh nghĩa xin vay "vốn lưu động" nhưng bản chất chứng từ là mua sắm TSCĐ, xây dựng nhà xưởng/dự án dài hạn → bắt buộc phân loại lại sản phẩm sang cho vay trung dài hạn/dự án (`P01 · POL-PUR-004` — HARD).

### 2.1. Cho vay Hạn mức vốn lưu động (`HMTD VLĐ`)
Áp dụng phương pháp vòng quay vốn lưu động chuẩn hóa theo `P01 · POL-NED-002`:

- **Bước 1 — Thẩm định Doanh thu thuần kế hoạch ($DT_{KH}$):**
  - So sánh $DT_{KH}$ với Doanh thu thuần thực hiện năm gần nhất ($DT_{TH}$).
  - Nếu tốc độ tăng trưởng $\frac{DT_{KH} - DT_{TH}}{DT_{TH}} > 30\%$ → bắt buộc kiểm tra hợp đồng đầu ra đã ký có hiệu lực chứng minh tối thiểu **50% phần doanh thu tăng thêm** (`P01 · POL-NED-003`). Nếu không chứng minh được, phải điều chỉnh giảm $DT_{KH}$ về mức có căn cứ thực tế khi tính hạn mức kiến nghị (`POL-NED-005`).

- **Bước 2 — Tính Tổng chi phí SXKD kế hoạch cần vốn lưu động ($CP_{SXKD\_KH}$):**
  - Tính tổng chi phí hoạt động bằng tiền phục vụ SXKD trong năm kế hoạch (loại trừ khấu hao TSCĐ và các khoản chi đầu tư/lợi nhuận không thuộc chi phí vận hành lưu động):
    $$CP_{SXKD\_KH} = \text{Giá vốn hàng bán}_{KH} + \text{Chi phí bán hàng}_{KH} + \text{Chi phí QLDN}_{KH} - \text{Khấu hao TSCĐ}_{KH}$$
  - *(Công thức đối chiếu tương đương khi bóc từ kế hoạch doanh thu – lợi nhuận hoạt động: $CP_{SXKD\_KH} = DT_{KH} - \text{EBIT}_{KH} - \text{Khấu hao TSCĐ}_{KH}$; kiểm tra tỷ lệ giá vốn và chi phí hoạt động kế hoạch không thấp hơn bất hợp lý so với tỷ lệ lịch sử trên `F01`).*

- **Bước 3 — Xác định Vòng quay vốn lưu động kế hoạch ($VQ_{VLĐ\_KH}$):**
  - Tính vòng quay thực tế năm gần nhất: $VQ_{VLĐ\_TH} = \dfrac{DT_{TH}}{\text{Tài sản ngắn hạn bình quân}_{TH}}$.
  - Kiểm tra ràng buộc `P01 · POL-NED-002`: $VQ_{VLĐ\_KH}$ **không được giả định nhanh hơn $VQ_{VLĐ\_TH}$ quá 20%** ($VQ_{VLĐ\_KH} \le 1,20 \times VQ_{VLĐ\_TH}$) nếu không có căn cứ thay đổi điều khoản hợp đồng rõ ràng. *(Lưu ý: Khách hàng muốn xin hạn mức cao thường cố tình giả định vòng quay VLĐ kế hoạch **chậm đi** so với thực tế; Analyst phải chất vấn nếu $VQ_{VLĐ\_KH} < VQ_{VLĐ\_TH}$ mà không có lý do mở rộng chu kỳ hợp lý).*

- **Bước 4 — Tính Nhu cầu vốn lưu động một vòng quay ($NC_{VLĐ}$):**
  $$NC_{VLĐ} = \frac{CP_{SXKD\_KH}}{VQ_{VLĐ\_KH}}$$

- **Bước 5 — Trừ Vốn tự có tham gia VLĐ và Nguồn vốn vay TCTD khác để ra Hạn mức tối đa:**
  $$\text{HMTD VLĐ tối đa tại DemoBank} = NC_{VLĐ} - \text{VCSH tham gia VLĐ} - \text{Vốn vay VLĐ tại các TCTD khác} - \text{Nguồn chiếm dụng ổn định khác (nếu tách riêng)}$$
  - *Cách xác định `VCSH tham gia VLĐ`:* Đối chiếu Vốn lưu động ròng tự có hiện hữu của doanh nghiệp ($\max(0,\; \text{VCSH đã loại vốn tăng ảo POL-LEG-006} + \text{Nợ dài hạn} - \text{Tài sản dài hạn})$) và cam kết vốn đối ứng trong phương án `B03`.
  - *Cách xác định `Vốn vay VLĐ tại các TCTD khác`:* Lấy hạn mức/dư nợ vay ngắn hạn VLĐ doanh nghiệp tiếp tục duy trì tại các ngân hàng khác theo kết quả đối chiếu `S4` (`M02`).
  - *Kiểm tra thời hạn:* Thời hạn duy trì HMTD `≤ 12 tháng` (`POL-REP-002`); thời hạn từng khế ước nhận nợ (giấy nhận nợ) `≤ chu kỳ SXKD / CCC` và tối đa **9 tháng** (hoặc **12 tháng** với nông nghiệp/xây lắp chứng minh được chu kỳ — `POL-REP-001`).

### 2.2. Cho vay Vốn lưu động theo món (Từng lần)
Áp dụng cho một thương vụ, lô hàng hoặc hợp đồng đầu ra xác định (`B02`):

1. **Sàng lọc & tính Tổng chi phí hợp lệ của phương án ($CP_{\text{hợp lệ}}$):**
   - Cộng giá trị các hợp đồng mua hàng, PO, hóa đơn, tờ khai hải quan, chi phí vận chuyển/nhân công trực tiếp phục vụ đúng phương án.
   - **Checklist 5 khoản bắt buộc loại trừ (`POL-PUR-002, POL-PUR-003, POL-NED-005`):**
     - Hóa đơn/chi phí đã thanh toán xong quá **6 tháng** trước ngày giải ngân;
     - Chi phí không có hợp đồng/chứng từ gốc hoặc đã được một khoản vay khác tại DemoBank/TCTD khác tài trợ (tài trợ trùng);
     - Giao dịch mua bán với bên liên quan `> 30%` giá trị phương án nhưng không chứng minh được đơn giá thị trường và luồng giao nhận hàng hóa thật;
     - Khoản thuế GTGT đầu vào được hoàn/khấu trừ ngay trong kỳ nếu phương án dòng tiền không cần tài trợ phần thuế này;
     - Biên lợi nhuận kỳ vọng của chính bên vay *(tuyệt đối không lấy giá trị Hợp đồng bán đầu ra làm tổng chi phí cần vay — chỉ tài trợ trên **chi phí đầu vào** thực tế)*.
2. **Xác định Số tiền cho vay tối đa của món vay (`P01 · POL-NED-001`):**
   $$\text{Mức cho vay tối đa} = \min\Big(80\% \times CP_{\text{hợp lệ}}\;;\; CP_{\text{hợp lệ}} - \text{Vốn tự có đã/sẽ tham gia} - \text{Tiền đặt cọc/ứng trước của bên mua} - \text{Vốn TCTD khác tài trợ}\Big)$$
   *(Đảm bảo khách hàng tham gia vốn tự có tối thiểu **20%** tổng chi phí phương án).*

### 2.3. Cho vay Dự án đầu tư / Mua sắm Tài sản cố định (`B04`)

1. **Thẩm định Tổng mức đầu tư (TMĐT) hợp lý & Pháp lý dự án:**
   - Rà soát cơ cấu TMĐT (chi phí đất/mặt bằng, xây dựng, thiết bị, tư vấn/quản lý dự án, chi phí dự phòng, lãi vay trong thời gian xây dựng) đối chiếu với báo giá nhà cung cấp, hợp đồng EPC/thi công, định mức suất đầu tư ngành. Loại bỏ phần chi phí kê khai khống hoặc chưa có dự toán cơ sở (`POL-NED-005`).
   - Kiểm tra đầy đủ chuỗi pháp lý dự án theo tiến độ: Chấp thuận chủ trương đầu tư / IRC, Quyết định giao đất/hợp đồng thuê đất, Quy hoạch 1/500, Thẩm duyệt PCCC, Quyết định phê duyệt ĐTM/Giấy phép môi trường (`POL-ESG-001`), Giấy phép xây dựng.
2. **Kiểm tra Vốn tự có đối ứng & Tiến độ tham gia vốn (`P01 · POL-NED-004`):**
   - Tỷ lệ vốn tự có tối thiểu: **≥ 30% TMĐT** đối với dự án đầu tư (hoặc **≥ 20%** đối với mua sắm máy móc thiết bị rời phục vụ SXKD hiện hữu).
   - **Chứng minh nguồn vốn tự có thật:** Phải chỉ rõ vốn tự có lấy từ đâu (tiền gửi hiện có trên sao kê `F04`, lợi nhuận tích lũy giữ lại bằng tiền, đợt góp vốn mới đã có biên bản & sao kê nộp tiền — không chấp nhận vốn tăng ảo `POL-LEG-006`). Vốn tự có phải được bỏ vào dự án **trước hoặc song song theo tỷ lệ** với vốn giải ngân ngân hàng.
3. **Bộ chỉ tiêu đánh giá hiệu quả tài chính dự án & Khả năng trả nợ:**
   - **Dòng tiền tự do của dự án ($FCF_t$) & Giá trị hiện tại ròng ($NPV$):**
     $$NPV = \sum_{t=0}^{n} \frac{CF_t}{(1 + r)^t}$$
     Trong đó $r$ là suất chiết khấu phản ánh chi phí sử dụng vốn bình quân (`WACC`) hoặc chi phí vốn mục tiêu của dự án. Yêu cầu cơ bản: $NPV > 0$.
   - **Tỷ suất hoàn vốn nội bộ ($IRR$):** Nghiệm $IRR$ thỏa mãn $\sum_{t=0}^{n} \frac{CF_t}{(1 + IRR)^t} = 0$. Dự án khả thi về tài chính khi $IRR > r$ (và cao hơn lãi suất cho vay trung dài hạn với biên độ an toàn hợp lý).
   - **Thời gian hoàn vốn ($PP$ / $DPP$ — có chiết khấu) & Cơ cấu thời hạn vay (`P01 · POL-REP-003`):**
     - Thời hạn cho vay dự án $\le \text{Thời gian hoàn vốn dự án} + 1\text{ năm}$, đồng thời không vượt trần tối đa **10 năm** (riêng dự án BĐS tối đa **7 năm**).
     - Thời gian ân hạn trả nợ gốc $\le \text{Thời gian xây dựng/lắp đặt} + 6\text{ tháng}$.
   - **Hệ số khả năng trả nợ dự án ($DSCR_t$) từng năm (`P01 §5.2`):**
     $$DSCR_t = \frac{\text{Dòng tiền thuần hoạt động dự án sẵn sàng trả nợ năm } t \;(\text{LNST}_t + \text{Khấu hao}_t + \text{Lãi vay}_t)}{\text{Nợ gốc đến hạn năm } t + \text{Chi phí lãi vay năm } t}$$
     Đối chiếu ngưỡng HARD tại `P01 §5.2`: $DSCR$ bình quân suốt vòng đời vay **≥ 1,30** và $DSCR_t$ từng năm (sau thời gian ân hạn) **≥ 1,10**.

---

## 3. Thẩm định nguồn trả nợ & Kịch bản bất lợi / Stress Test (S8)

> **Nguyên tắc cốt lõi (`P01 · POL-REP-004` — KO):** Nguồn trả nợ chính bắt buộc phải là **dòng tiền từ hoạt động SXKD / phương án / dự án**. Tài sản bảo đảm chỉ là nguồn thu hồi nợ thứ cấp khi rủi ro xảy ra; tuyệt đối không đề xuất cấp tín dụng cho một phương án dòng tiền mất khả năng trả nợ chỉ vì tài sản thế chấp có giá trị lớn.

### 3.1. Lập bảng dòng tiền trả nợ theo kỳ (`Cashflow Waterfall`)
Tùy loại khoản vay, lập bảng theo **tháng/quý** (đối với VLĐ theo món & HMTD VLĐ) hoặc theo **bán niên/năm** (đối với vay dự án/TSCĐ) theo đúng thứ tự ưu tiên thanh toán:

| STT | Chỉ tiêu dòng tiền theo kỳ $t$ | Cách xác định & Kiểm chứng dữ kiện |
|---:|---|---|
| **1** | **Tiền tồn đầu kỳ khả dụng** | Số dư tiền mặt/tiền gửi thực tế không bị phong tỏa tại đầu kỳ 1 (`F01`/`F04`). |
| **2** | **(+) Tiền thực thu từ HĐKD trong kỳ** | Tính theo lịch thu tiền hợp đồng đầu ra và độ trễ `DSO` thực tế (không bê nguyên doanh thu ghi nhận kế toán nếu bán chịu qua kỳ sau). |
| **3** | **(−) Chi vận hành bằng tiền** | Chi mua nguyên vật liệu/hàng hóa (theo lịch `DPO`), lương nhân công, điện nước, chi phí bán hàng & quản lý (không gồm khấu hao), nộp thuế GTGT/TNDN. |
| **4** | **(−) CAPEX duy trì bắt buộc & Chia cổ tức tiền mặt** | Chi sửa chữa/thay thế tài sản thiết yếu và các khoản chi ngoài HĐKD không thể hoãn. |
| **5** | **(=) Dòng tiền thuần sẵn sàng trả nợ (`CFADS`)** | $\text{Mục } (2) - \text{Mục } (3) - \text{Mục } (4)$ *(kiểm tra bổ sung đệm tiền đầu kỳ Mục 1 khi xét thanh khoản tháng)*. |
| **6** | **(−) Nghĩa vụ trả nợ hiện hữu (Gốc + Lãi nợ cũ)** | Lấy đầy đủ lịch trả nợ tại DemoBank (`X02`), tại các TCTD khác (`X01`/`F03`, bao gồm cả nợ phát hiện thêm ở `S4`) và nợ vay phi TCTD đến hạn. |
| **7** | **(−) Nghĩa vụ trả nợ khoản vay mới đề xuất (Gốc + Lãi)** | Tính theo lịch giải ngân dự kiến, lãi suất đề xuất và lịch trả gốc/lãi của phương án đang thẩm định. |
| **8** | **(=) Thặng dư / Thiếu hụt dòng tiền ròng trong kỳ** | $\text{CFADS} - \text{Mục } (6) - \text{Mục } (7)$. |
| **9** | **Số dư tiền tích lũy cuối kỳ & `DSCR` kỳ $t$** | $\text{Tiền đầu kỳ} + \text{Thặng dư/Thiếu hụt kỳ } t$; $\quad DSCR_t = \dfrac{\text{CFADS}_t}{\text{Mục } (6) + \text{Mục } (7)}$. |

- **Điểm kiểm tra bắt buộc trên bảng dòng tiền:**
  - Có tháng/quý nào dòng tiền tích lũy bị **âm** (điểm gãy thanh khoản cục bộ) dù cả năm vẫn dương hay không?
  - Ngày đáo hạn khoản vay mới có trùng tháng với kỳ đáo hạn một khoản nợ cũ quy mô lớn (`≥ 20% tổng dư nợ`) hay không (`P01 · POL-REP-006` — cảnh báo áp lực thanh khoản dồn cục).

### 3.2. Thiết kế kịch bản Stress Test chuẩn hóa
Đối với mọi khoản vay trung – dài hạn và HMTD `≥ 20 tỷ đồng`, bắt buộc chạy kiểm định sức chịu đựng (`Stress Test`) theo bộ tham số tại `P01 · POL-REP-005` (và khuyến nghị áp dụng tương tự cho các hồ sơ có biên dòng tiền mỏng):

| Kịch bản | Tham số biến động giả định | Tác động tài chính cần tính lại | Ngưỡng kiểm tra & Hành động |
|---|---|---|---|
| **Base Case** *(Cơ sở)* | Giả định đã hiệu chỉnh hợp lý bởi Analyst (không dùng nguyên số lạc quan của KH nếu thiếu căn cứ) | `CFADS`, `DSCR` từng kỳ, điểm dư tiền tối thiểu | Phải đạt ngưỡng ngành tại `P01 §5.2` (`DSCR ≥ 1,20 – 1,30`). |
| **Stress 1 — Cú sốc Doanh thu / Biên gộp** | Doanh thu sụt giảm **−15%** so với kịch bản cơ sở *(hoặc đơn giá bán giảm / giá vốn tăng tương ứng)* (`POL-REP-005a`) | Lợi nhuận gộp và `CFADS` giảm nhanh hơn 15% do định phí vận hành không giảm tương ứng (đòn bẩy hoạt động) | Kiểm tra `DSCR sau stress ≥ 1,00` (`POL-REP-005` — HARD). |
| **Stress 2 — Cú sốc Thu hồi công nợ** | Kỳ thu tiền bình quân (`DSO`) kéo dài thêm **+30 ngày** (`POL-REP-005b`) | Tiền thu bán hàng bị đẩy lùi sang kỳ sau, làm tăng nhu cầu vốn lưu động bị giam và tạo nguy cơ thiếu hụt tiền mặt đúng kỳ trả gốc | Kiểm tra tháng/quý thiếu hụt thanh khoản và khả năng cần kéo dài kỳ hạn khế ước (trong trần `POL-REP-001`). |
| **Stress 3 — Cú sốc Lãi suất** | Lãi suất vay toàn bộ dư nợ chịu lãi tăng thêm **+2,0%/năm** (`POL-REP-005c`) | Chi phí lãi vay của cả nợ hiện hữu (lãi suất thả nổi) và khoản vay mới cùng tăng, kéo giảm `ICR` và `DSCR` | Kiểm tra `DSCR sau stress ≥ 1,00` (`POL-REP-005` — HARD). |
| **Stress 4 — Đặc thù Dự án đầu tư** *(khi vay dự án/TSCĐ)* | Chậm tiến độ đưa vào vận hành thương mại **3–6 tháng** và/hoặc đội tổng mức đầu tư **+10% đến +15%** | Tăng lãi vay thời gian xây dựng, phát sinh thiếu hụt nguồn vốn hoàn thành dự án và lùi thời điểm có dòng tiền trả kỳ gốc đầu tiên sau ân hạn | Kiểm tra nguồn vốn tự có dự phòng của chủ đầu tư và độ trễ thời gian ân hạn gốc (`POL-REP-003`). |
| **Combined Downside** *(Kết hợp tham khảo)* | Tổ hợp bất lợi khả dĩ theo rủi ro ngành (ví dụ: Doanh thu `−10%` đồng thời `DSO +20 ngày` và lãi suất `+1,5%`) | Xác định "điểm gãy" (`Break-even point`: doanh thu tối đa có thể giảm bao nhiêu % trước khi `DSCR = 1,00`) | Nếu `DSCR sau stress < 1,00`: bắt buộc thiết kế **biện pháp giảm thiểu định lượng được** (quỹ dự phòng trả nợ DSRA, cam kết hỗ trợ vốn của công ty mẹ/cổ đông có chứng minh năng lực, giảm hạn mức vay, kéo giãn lịch trả gốc phù hợp vòng đời tài sản) hoặc trình ngoại lệ HARD theo `P01 §7.4`. |

---

## 4. Catalog Red Flags Phương án KD & Nguồn trả nợ

| Mã | Dấu hiệu bất thường (Red Flag) | Chứng cứ đối chiếu | Hành động đề xuất của Analyst / Agent |
|---|---|---|---|
| **RF-BIZ-01** | Kế hoạch doanh thu tăng vọt (`> 30%`) so với thực tế năm trước nhưng chỉ có bản dự phóng Excel hoặc hợp đồng khung không cam kết sản lượng | `B03` vs `F01`, `B02` | Áp dụng `P01 · POL-NED-003` & `POL-NED-005`: yêu cầu cung cấp hợp đồng/PO đã ký chứng minh `≥ 50%` phần tăng thêm; nếu không có, cắt giảm doanh thu kế hoạch về mức cơ sở thực tế để tính lại hạn mức kiến nghị. |
| **RF-BIZ-02** | Kỳ hạn khế ước nhận nợ đề xuất ngắn hơn Chu kỳ chuyển đổi tiền mặt (`CCC`) hoặc lịch nghiệm thu thanh toán thực tế của hợp đồng đầu ra | `A01`, `B02`, `B03` vs `CCC` (`M03 §2.3`) | Cảnh báo rủi ro chắc chắn quá hạn/phải đảo nợ khi khế ước đến hạn mà hàng chưa thu được tiền; cấu trúc lại kỳ hạn nhận nợ khớp `CCC` trong trần `P01 · POL-REP-001` hoặc từ chối nếu vượt trần cho phép. |
| **RF-BIZ-03** | Khách hàng lấy nguyên tổng giá trị hợp đồng bán hàng đầu ra (hoặc doanh thu dự kiến) làm số tiền xin vay mà không trừ biên lợi nhuận, vốn tự có đối ứng và tiền ứng trước của bên mua | `A01`, `B03` vs `B02` | Tính lại nhu cầu vốn dựa trên **chi phí đầu vào hợp lệ** và áp trần tỷ lệ cho vay `≤ 80%` theo `P01 · POL-NED-001`. |
| **RF-BIZ-04** | Xin vay ngắn hạn bổ sung VLĐ nhưng hồ sơ chứng từ thực chất là thanh toán mua máy móc dây chuyền, xây dựng nhà xưởng hoặc bù đắp hóa đơn đã trả tiền quá 6 tháng | `A01` vs `B02`, `F04`, `TK 211/241` | Nếu hóa đơn đã thanh toán `> 6 tháng` → loại trừ ngay (`P01 · POL-PUR-002` — KO). Nếu là đầu tư TSCĐ/dự án → yêu cầu chuyển đúng sản phẩm vay trung dài hạn và thẩm định theo chuẩn dự án (`POL-PUR-004`). |
| **RF-BIZ-05** | Dự án đầu tư chưa hoàn tất pháp lý cốt lõi (chủ trương đầu tư, đất đai, GPXD, ĐTM) nhưng đề nghị giải ngân thi công | `B04`, `L04` | Dừng giải ngân/không trình vượt điều kiện pháp lý (`P01 · POL-ESG-001`, `P01 §7.1` ngành Hạn chế với dự án BĐS chưa đủ pháp lý); đưa các thủ tục còn đang cấp vào điều kiện tiên quyết nghiêm ngặt nếu luật cho phép. |
| **RF-BIZ-06** | Đáo hạn đồng loạt nhiều khoản nợ lớn (`≥ 20% tổng dư nợ`) tại các TCTD khác đúng vào tháng/quý trả nợ khoản vay mới | `B03`, `X01`, `F03` | Ghi nhận cảnh báo dồn cục thanh khoản `P01 · POL-REP-006` (SOFT); kiểm tra khả năng tái cấp hạn mức tại các TCTD kia và kiểm soát chặt giải ngân trực tiếp cho nhà cung cấp (`POL-COV-003`) để ngăn khách hàng rút tiền DemoBank đi trả nợ ngân hàng khác. |
| **RF-BIZ-07** | Phương án kinh doanh mua đầu vào từ Công ty A và bán đầu ra cho Công ty B có dấu hiệu khép kín trong nhóm liên quan với biên lợi nhuận cố định bất thường | `B02`, `L05` (`entity_map_at_T`), `F04` | Rủi ro cực cao về **hóa đơn khống / tạo phương án giả để rút vốn tín dụng**; bắt buộc kiểm tra vận đơn, phiếu nhập xuất kho, tồn kho thực tế (`X04`) và giá thị trường theo `P01 · POL-PUR-003`. |
| **RF-BIZ-08** | Phương án có `DSCR < 1,0` ngay từ kịch bản cơ sở (hoặc âm dòng tiền HĐKD kéo dài) nhưng RM đề xuất duyệt vì "TSBĐ là bất động sản đẹp, LTV thấp" | `B03`, `C01`/`C02` | Bác bỏ lập luận dựa vào TSBĐ theo nguyên tắc KO tại `P01 · POL-REP-004` và `P02 · POL-COL-001`; kiến nghị không cấp tín dụng hoặc yêu cầu cấu trúc lại quy mô/nguồn vốn đến khi nguồn trả nợ chính khả thi. |
