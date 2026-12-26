"""Bộ template thẩm định mặc định (Phụ lục A của `appraisal-page-spec.md`).

7 trang, 24 section (21 section chạy lượt điều tra, 3 section chỉ SYSTEM/FORMULA).
Field COMMENTARY được service tự tạo cho mỗi section nên không liệt kê ở đây.
Ô kết luận sàng lọc `SCREENING_FIELD_CODE` quyết định khóa giai đoạn, xem `services/flow.py`.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.modules.appraisal.enums import (
    AppraisalDataType,
    AppraisalLayout,
    AppraisalShowCondition,
    AppraisalSourceType,
)

DEFAULT_TEMPLATE_NAME = "Mẫu thẩm định KHDN mặc định"
DEFAULT_TEMPLATE_DESCRIPTION = (
    "Bộ mẫu thẩm định khách hàng doanh nghiệp mặc định gồm 7 trang, 24 section theo Phụ lục A."
)


@dataclass(frozen=True)
class FieldDefault:
    code: str
    name: str
    source_type: AppraisalSourceType
    data_type: AppraisalDataType
    source_key: str | None = None
    formula_key: str | None = None
    options: tuple[str, ...] | None = None
    hint: str | None = None


@dataclass(frozen=True)
class SectionDefault:
    title: str
    layout: AppraisalLayout
    fields: tuple[FieldDefault, ...]
    instruction: str | None = None


@dataclass(frozen=True)
class PageDefault:
    title: str
    sections: tuple[SectionDefault, ...]
    show_condition: AppraisalShowCondition | None = None


def _sys(code: str, name: str, source_key: str, data_type: AppraisalDataType) -> FieldDefault:
    return FieldDefault(code, name, AppraisalSourceType.SYSTEM, data_type, source_key=source_key)


def _ext(
    code: str,
    name: str,
    data_type: AppraisalDataType,
    *,
    options: tuple[str, ...] | None = None,
    hint: str | None = None,
) -> FieldDefault:
    return FieldDefault(code, name, AppraisalSourceType.EXTRACT, data_type, options=options, hint=hint)


def _frm(code: str, name: str, formula_key: str, data_type: AppraisalDataType) -> FieldDefault:
    return FieldDefault(code, name, AppraisalSourceType.FORMULA, data_type, formula_key=formula_key)


_MONEY = AppraisalDataType.MONEY
_PERCENT = AppraisalDataType.PERCENT
_NUMBER = AppraisalDataType.NUMBER
_TEXT = AppraisalDataType.TEXT
_DATE = AppraisalDataType.DATE
_BOOLEAN = AppraisalDataType.BOOLEAN
_CHOICE = AppraisalDataType.CHOICE

# Ô kết luận sàng lọc: quyết định khóa giai đoạn sau (`services/flow.py`)
SCREENING_FIELD_CODE = "ket_luan_sang_loc"
SCREENING_PASS = "Đạt"
SCREENING_NEEDS_SUPPLEMENT = "Cần bổ sung"
SCREENING_FAIL = "Không đạt"
SCREENING_OPTIONS: tuple[str, ...] = (SCREENING_PASS, SCREENING_NEEDS_SUPPLEMENT, SCREENING_FAIL)

# Section đối chiếu chéo mặc định (chỉ FORMULA, đặt đầu trang "Điều kiện và rủi ro")
CROSS_CHECK_SECTION_TITLE = "Đối chiếu chéo"

# Section điểm cần làm rõ (thay thế "Rủi ro và biện pháp giảm thiểu") và đánh giá tổng hợp cuối GĐ 4
CLARIFICATION_SECTION_TITLE = "Điểm cần làm rõ"
LEGACY_RISK_SECTION_TITLE = "Rủi ro và biện pháp giảm thiểu"
OVERALL_ASSESSMENT_SECTION_TITLE = "Đánh giá tổng hợp"

# Section nhận định đầu mỗi trang Giai đoạn 3 (chỉ nhận xét tổng hợp + 1 ô đánh giá trụ cột, không khóa GĐ 4)
DETAIL_SUMMARY_SECTION_TITLES: frozenset[str] = frozenset(
    {
        "Nhận định kinh doanh",
        "Nhận định tài chính",
        "Nhận định phương án vay",
        "Nhận định tài sản bảo đảm",
    }
)
PILLAR_VERDICT_FIELD_CODE = "danh_gia_tru_cot"
PILLAR_VERDICT_PASS = "Đạt"
PILLAR_VERDICT_CLARIFY = "Cần làm rõ"
PILLAR_VERDICT_FAIL = "Không đạt"
PILLAR_VERDICT_OPTIONS: tuple[str, ...] = (
    PILLAR_VERDICT_PASS,
    PILLAR_VERDICT_CLARIFY,
    PILLAR_VERDICT_FAIL,
)


def _pillar_verdict(hint: str) -> FieldDefault:
    return _ext(
        PILLAR_VERDICT_FIELD_CODE,
        "Đánh giá trụ cột",
        _CHOICE,
        options=PILLAR_VERDICT_OPTIONS,
        hint=hint,
    )


def _screening(hint: str) -> FieldDefault:
    return _ext(SCREENING_FIELD_CODE, "Kết luận sàng lọc", _CHOICE, options=SCREENING_OPTIONS, hint=hint)


# Cân đối kế toán: dùng chung cho cả A.4.1 (năm) và A.4.2 (giữa niên độ)
_BALANCE_SHEET_FIELDS: tuple[FieldDefault, ...] = (
    _ext("tien_va_tuong_duong", "Tiền và tương đương tiền", _MONEY),
    _ext("phai_thu_ngan_han", "Các khoản phải thu ngắn hạn", _MONEY),
    _ext("hang_ton_kho", "Hàng tồn kho", _MONEY),
    _ext("tai_san_ngan_han", "Tài sản ngắn hạn", _MONEY),
    _ext("tong_tai_san", "Tổng tài sản", _MONEY),
    _ext("no_ngan_han", "Nợ ngắn hạn", _MONEY),
    _ext("vay_ngan_han", "Vay và nợ thuê tài chính ngắn hạn", _MONEY),
    _ext("vay_dai_han", "Vay và nợ thuê tài chính dài hạn", _MONEY),
    _ext("no_phai_tra", "Nợ phải trả", _MONEY),
    _ext("von_chu_so_huu", "Vốn chủ sở hữu", _MONEY),
    _ext("tong_nguon_von", "Tổng nguồn vốn", _MONEY),
)

# Kết quả kinh doanh: dùng chung cho cả A.4.3 (năm) và A.4.4 (giữa niên độ)
_INCOME_STATEMENT_FIELDS: tuple[FieldDefault, ...] = (
    _ext("doanh_thu_thuan", "Doanh thu thuần", _MONEY),
    _ext("gia_von_hang_ban", "Giá vốn hàng bán", _MONEY),
    _ext("loi_nhuan_gop", "Lợi nhuận gộp", _MONEY),
    _ext("chi_phi_ban_hang", "Chi phí bán hàng", _MONEY),
    _ext("chi_phi_quan_ly", "Chi phí quản lý doanh nghiệp", _MONEY),
    _ext("chi_phi_lai_vay", "Chi phí lãi vay", _MONEY),
    _ext("loi_nhuan_truoc_thue", "Lợi nhuận trước thuế", _MONEY),
    _ext("loi_nhuan_sau_thue", "Lợi nhuận sau thuế", _MONEY),
)


DEFAULT_PAGES: tuple[PageDefault, ...] = (
    # A.1. Trang Pháp lý
    PageDefault(
        title="Pháp lý",
        sections=(
            SectionDefault(
                title="Thông tin doanh nghiệp (LOS)",
                layout=AppraisalLayout.SINGLE,
                instruction=None,  # chỉ SYSTEM, không có turn
                fields=(
                    _sys("ten_doanh_nghiep", "Tên doanh nghiệp", "los.company_name", _TEXT),
                    _sys("ma_so_thue", "Mã số thuế", "los.tax_code", _TEXT),
                    _sys("loai_hinh_doanh_nghiep", "Loại hình doanh nghiệp", "los.company_type", _TEXT),
                    _sys("nguoi_dai_dien_los", "Người đại diện theo pháp luật", "los.legal_representative", _TEXT),
                    _sys("dia_chi", "Địa chỉ trụ sở", "los.business_address", _TEXT),
                    _sys("nganh_nghe_los", "Ngành nghề", "los.industry", _TEXT),
                    _sys("ngay_thanh_lap", "Ngày thành lập", "los.established_date", _DATE),
                    _sys("von_dieu_le_los", "Vốn điều lệ", "los.charter_capital", _MONEY),
                ),
            ),
            SectionDefault(
                title="Đăng ký doanh nghiệp",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Nguồn: Giấy chứng nhận ĐKDN bản mới nhất. Đối chiếu với thông tin LOS, nêu điểm lệch "
                    "trong nhận xét (vốn điều lệ, người đại diện, tên)."
                ),
                fields=(
                    _ext("so_gcn_dkdn", "Số GCN ĐKDN", _TEXT),
                    _ext("lan_thay_doi", "Đăng ký thay đổi lần thứ", _NUMBER),
                    _ext("ngay_thay_doi_gan_nhat", "Ngày đăng ký thay đổi gần nhất", _DATE),
                    _ext("noi_cap", "Cơ quan cấp", _TEXT),
                    _ext("nganh_nghe_chinh", "Ngành nghề kinh doanh chính", _TEXT),
                    _ext("von_dieu_le_dkdn", "Vốn điều lệ theo ĐKDN", _MONEY),
                    _ext("nguoi_dai_dien_dkdn", "Người đại diện theo pháp luật", _TEXT),
                    _ext("chuc_vu_nguoi_dai_dien", "Chức vụ người đại diện", _TEXT),
                    _screening(
                        "Không đạt: doanh nghiệp không còn tư cách pháp lý để vay (giải thể, phá sản, tạm ngừng "
                        "kinh doanh, bị thu hồi GCN). Cần bổ sung: giấy tờ cũ, thiếu hoặc lệch thông tin với LOS "
                        "nhưng khắc phục được. Đạt: không có các vấn đề trên."
                    ),
                ),
            ),
            SectionDefault(
                title="Ngành nghề và chính sách",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Nguồn: GCN ĐKDN, giấy đề nghị vay vốn và văn bản quy định trong kho tri thức (knowledge_base). "
                    "Đối chiếu ngành nghề kinh doanh và mục đích vay với các lĩnh vực mà quy định không cho phép "
                    "hoặc hạn chế cấp tín dụng. Chỉ kết luận theo căn cứ tìm được."
                ),
                fields=(
                    _ext("nganh_nghe_doi_chieu", "Ngành nghề và mục đích vay đã đối chiếu", _TEXT),
                    _ext("can_cu_chinh_sach", "Căn cứ quy định", _TEXT),
                    _screening(
                        "Không đạt: ngành nghề hoặc mục đích vay thuộc lĩnh vực quy định không cho phép cấp tín "
                        "dụng. Cần bổ sung: thuộc lĩnh vực hạn chế/có điều kiện, hoặc không tìm thấy căn cứ quy "
                        "định để kết luận. Đạt: có căn cứ cho thấy không thuộc các lĩnh vực trên."
                    ),
                ),
            ),
            SectionDefault(
                title="Hồ sơ pháp lý",
                layout=AppraisalLayout.LIST,
                instruction=(
                    "Nguồn: danh mục tài liệu của hồ sơ. Kiểm tra các loại hồ sơ pháp lý cơ bản của KHDN "
                    "(GCN ĐKDN, điều lệ, quyết định bổ nhiệm người đại diện và kế toán trưởng, BCTC, "
                    "phương án vay, giấy đề nghị vay); mỗi loại một dòng."
                ),
                fields=(
                    _ext("loai_ho_so", "Loại hồ sơ", _TEXT),
                    _ext("tinh_trang", "Tình trạng", _CHOICE, options=("Có", "Thiếu", "Hết hiệu lực")),
                    _ext("ghi_chu", "Ghi chú", _TEXT),
                ),
            ),
            SectionDefault(
                title="Công ty liên quan",
                layout=AppraisalLayout.LIST,
                instruction="Nguồn: thuyết minh BCTC, báo cáo thường niên, nghị quyết HĐQT.",
                fields=(
                    _ext("ten_cong_ty", "Tên công ty liên quan", _TEXT),
                    _ext(
                        "quan_he",
                        "Quan hệ",
                        _CHOICE,
                        options=("Công ty con", "Công ty liên kết", "Công ty mẹ", "Khác"),
                    ),
                    _ext("ty_le_so_huu", "Tỷ lệ sở hữu", _PERCENT),
                    _ext("nganh_nghe", "Ngành nghề chính", _TEXT),
                ),
            ),
        ),
    ),
    # A.2. Trang Quan hệ tín dụng
    PageDefault(
        title="Quan hệ tín dụng",
        sections=(
            SectionDefault(
                title="Tổng hợp CIC",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Nhận xét lịch sử tín dụng, nợ nhóm 2 trở lên, mức độ tập trung dư nợ, "
                    "đối chiếu dư nợ CIC với vay trên BCTC gần nhất."
                ),
                fields=(
                    _sys("diem_tin_dung", "Điểm tín dụng", "cic.credit_score", _NUMBER),
                    _sys("nhom_no_cao_nhat", "Nhóm nợ", "cic.risk_group", _TEXT),
                    _sys("tong_du_no_cic", "Tổng dư nợ tại các TCTD", "cic.total_debt", _MONEY),
                    _sys("ngay_bao_cao_cic", "Ngày báo cáo CIC", "cic.as_of", _DATE),
                ),
            ),
            SectionDefault(
                title="Dư nợ tại các TCTD",
                layout=AppraisalLayout.LIST,
                instruction=None,  # chỉ SYSTEM, không có turn
                fields=(
                    _sys("tctd", "Tổ chức tín dụng", "cic.debts.lender", _TEXT),
                    _sys("du_no", "Dư nợ", "cic.debts.balance", _MONEY),
                    _sys("nhom_no", "Nhóm nợ", "cic.debts.group", _TEXT),
                    _sys("loai_khoan_vay", "Loại khoản vay", "cic.debts.facility_type", _TEXT),
                    _sys("ngay_dao_han", "Ngày đáo hạn", "cic.debts.maturity_to", _DATE),
                ),
            ),
            SectionDefault(
                title="Giao dịch tài khoản",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "So doanh số ghi có với doanh thu trên BCTC; nêu giao dịch bất thường, "
                    "chuyển tiền lòng vòng với công ty liên quan (nếu thấy)."
                ),
                fields=(
                    _sys("tong_so_du", "Tổng số dư tài khoản", "t24.total_balance", _MONEY),
                    _sys("doanh_so_ghi_co_12t", "Doanh số ghi có 12 tháng", "t24.total_credit_12m", _MONEY),
                    _sys("doanh_so_ghi_no_12t", "Doanh số ghi nợ 12 tháng", "t24.total_debit_12m", _MONEY),
                ),
            ),
        ),
    ),
    # A.3. Trang Kinh doanh
    PageDefault(
        title="Kinh doanh",
        sections=(
            SectionDefault(
                title="Nhận định kinh doanh",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Tổng hợp ngắn gọn (3–4 câu) cho người quyết định khoản vay từ các mục của trang Kinh doanh: "
                    "doanh nghiệp tạo doanh thu chính từ đâu và quy mô hoạt động ra sao; điểm đáng lưu ý nhất về "
                    "đầu vào, đầu ra hoặc mức độ phụ thuộc; và thông tin quan trọng nào còn thiếu trong hồ sơ "
                    "(như công suất, khách hàng lớn). Không kể lại bảng; giải thích rõ căn cứ cho ô Đánh giá trụ cột."
                ),
                fields=(
                    _pillar_verdict(
                        "Không đạt: mô hình kinh doanh đình trệ, mất thị trường/đầu ra chính hoặc phụ thuộc cực đoan "
                        "không kiểm soát được. Cần làm rõ: thiếu thông tin trọng yếu (công suất, khách hàng/NCC chính) "
                        "hoặc có biến động bất thường cần giải trình. Đạt: hoạt động ổn định, đầu vào/đầu ra và nguồn "
                        "doanh thu rõ ràng."
                    ),
                ),
            ),
            SectionDefault(
                title="Mô hình hoạt động",
                layout=AppraisalLayout.SINGLE,
                instruction="Nguồn: báo cáo thường niên, Giấy chứng nhận ĐKDN.",
                fields=(
                    _ext(
                        "loai_hinh_kinh_doanh",
                        "Loại hình",
                        _CHOICE,
                        options=("Sản xuất", "Thương mại", "Thi công, xây lắp", "Vận tải", "Khác"),
                    ),
                    _ext("san_pham_chinh", "Sản phẩm, dịch vụ chính", _TEXT),
                    _ext("dia_diem_hoat_dong", "Địa điểm hoạt động, nhà máy", _TEXT),
                    _ext("so_lao_dong", "Số lao động", _NUMBER),
                    _ext("nam_bat_dau_hoat_dong", "Năm bắt đầu hoạt động ngành chính", _NUMBER),
                    _ext("nang_luc_san_xuat", "Quy mô, công suất", _TEXT),
                ),
            ),
            SectionDefault(
                title="Đầu vào, đầu ra",
                layout=AppraisalLayout.SINGLE,
                instruction="Nguồn: báo cáo thường niên, phương án vay.",
                fields=(
                    _ext("nguyen_lieu_dau_vao", "Nguyên liệu, hàng hóa đầu vào chính", _TEXT),
                    _ext("nha_cung_cap_chinh", "Nhà cung cấp chính", _TEXT),
                    _ext("thi_truong_tieu_thu", "Thị trường tiêu thụ", _TEXT),
                    _ext("khach_hang_chinh", "Khách hàng chính", _TEXT),
                    _ext("ty_trong_xuat_khau", "Tỷ trọng xuất khẩu", _PERCENT),
                ),
            ),
            SectionDefault(
                title="Cơ cấu doanh thu",
                layout=AppraisalLayout.LIST,
                instruction="Nguồn: thuyết minh BCTC năm gần nhất (báo cáo bộ phận), báo cáo thường niên.",
                fields=(
                    _ext("mang_kinh_doanh", "Sản phẩm, mảng kinh doanh", _TEXT),
                    _ext("doanh_thu_mang", "Doanh thu", _MONEY),
                    _ext("ty_trong_doanh_thu", "Tỷ trọng", _PERCENT),
                ),
            ),
        ),
    ),
    # A.4. Trang Tài chính
    PageDefault(
        title="Tài chính",
        sections=(
            SectionDefault(
                title="Nhận định tài chính",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Tổng hợp ngắn gọn (3–4 câu) cho người quyết định khoản vay từ BCTC, lưu chuyển tiền và các hệ số "
                    "tài chính của trang Tài chính: xu hướng doanh thu/lợi nhuận và biên lợi nhuận; chất lượng dòng tiền "
                    "kinh doanh (dương hay âm so với lợi nhuận); mức độ đòn bẩy, khả năng thanh toán ngắn hạn và điểm "
                    "bất thường lớn nhất nếu có. Không kể lại bảng; giải thích rõ căn cứ cho ô Đánh giá trụ cột."
                ),
                fields=(
                    _pillar_verdict(
                        "Không đạt: thua lỗ kéo dài, mất cân đối thanh khoản nghiêm trọng (thanh toán ngắn hạn < 1), "
                        "dòng tiền kinh doanh âm kéo dài hoặc đòn bẩy quá cao đe dọa trả nợ. Cần làm rõ: có biến động "
                        "lớn/trái chiều giữa lợi nhuận và dòng tiền, thiếu kỳ BCTC hoặc sai lệch số liệu cần giải trình. "
                        "Đạt: tình hình tài chính lành mạnh, dòng tiền và khả năng thanh toán đáp ứng nghĩa vụ nợ."
                    ),
                ),
            ),
            SectionDefault(
                title="Cân đối kế toán (năm)",
                layout=AppraisalLayout.PERIOD,
                instruction=(
                    "Nguồn: BCTC năm đã kiểm toán, 2 năm gần nhất (kỳ dạng YYYY). Lấy số hợp nhất nếu có cả "
                    "riêng và hợp nhất; nhận xét khoản mục chiếm trên 10% tổng tài sản và biến động lớn giữa các kỳ."
                ),
                fields=_BALANCE_SHEET_FIELDS,
            ),
            SectionDefault(
                title="Cân đối kế toán (giữa niên độ)",
                layout=AppraisalLayout.PERIOD,
                instruction=(
                    "Nguồn: BCTC giữa niên độ (soát xét) gần nhất và cùng kỳ năm trước (kỳ dạng YYYY-6T hoặc "
                    "YYYY-Qn). Lấy số hợp nhất nếu có cả riêng và hợp nhất; nhận xét khoản mục chiếm trên 10% "
                    "tổng tài sản và biến động lớn giữa các kỳ."
                ),
                fields=_BALANCE_SHEET_FIELDS,
            ),
            SectionDefault(
                title="KQKD (năm)",
                layout=AppraisalLayout.PERIOD,
                instruction=(
                    "Nguồn: BCTC năm đã kiểm toán, 2 năm gần nhất (kỳ dạng YYYY). Nhận xét xu hướng doanh thu, "
                    "lợi nhuận và lý do biến động nếu BCTC hoặc báo cáo thường niên có nêu."
                ),
                fields=_INCOME_STATEMENT_FIELDS,
            ),
            SectionDefault(
                title="KQKD (giữa niên độ)",
                layout=AppraisalLayout.PERIOD,
                instruction=(
                    "Nguồn: BCTC giữa niên độ gần nhất và cùng kỳ năm trước (kỳ dạng YYYY-6T hoặc YYYY-Qn). "
                    "Nhận xét xu hướng doanh thu, lợi nhuận và lý do biến động nếu BCTC hoặc báo cáo thường niên có nêu."
                ),
                fields=_INCOME_STATEMENT_FIELDS,
            ),
            SectionDefault(
                title="Lưu chuyển tiền (năm)",
                layout=AppraisalLayout.PERIOD,
                instruction=(
                    "Nguồn: BCTC năm đã kiểm toán (kỳ dạng YYYY). "
                    "Nhận xét dòng tiền kinh doanh âm/dương, tần suất âm, nguồn bù đắp."
                ),
                fields=(
                    _ext("lctt_kinh_doanh", "Lưu chuyển tiền thuần từ HĐKD", _MONEY),
                    _ext("lctt_dau_tu", "Lưu chuyển tiền thuần từ HĐ đầu tư", _MONEY),
                    _ext("lctt_tai_chinh", "Lưu chuyển tiền thuần từ HĐ tài chính", _MONEY),
                    _ext("tien_cuoi_ky", "Tiền và tương đương tiền cuối kỳ", _MONEY),
                ),
            ),
            SectionDefault(
                title="Hệ số",
                layout=AppraisalLayout.PERIOD,
                instruction=None,  # chỉ FORMULA, không có turn
                fields=(
                    _frm("hs_tang_truong_doanh_thu", "Tăng trưởng doanh thu", "tang_truong_doanh_thu", _PERCENT),
                    _frm("hs_tang_truong_loi_nhuan", "Tăng trưởng lợi nhuận", "tang_truong_loi_nhuan", _PERCENT),
                    _frm("hs_ros", "LNST / Doanh thu (ROS)", "ros", _PERCENT),
                    _frm("hs_roe", "LNST / VCSH (ROE)", "roe", _PERCENT),
                    _frm("hs_roa", "LNST / Tổng tài sản (ROA)", "roa", _PERCENT),
                    _frm("hs_bien_loi_nhuan_gop", "Lợi nhuận gộp / Doanh thu", "bien_loi_nhuan_gop", _PERCENT),
                    _frm("hs_ty_le_chi_phi", "CP bán hàng và quản lý / Doanh thu", "ty_le_chi_phi", _PERCENT),
                    _frm("hs_thanh_toan_ngan_han", "Khả năng thanh toán ngắn hạn", "thanh_toan_ngan_han", _NUMBER),
                    _frm("hs_he_so_no", "Hệ số nợ", "he_so_no", _PERCENT),
                    _frm("hs_don_bay", "Hệ số đòn bẩy", "don_bay", _NUMBER),
                    _frm("hs_tu_tai_tro", "Tỷ suất tự tài trợ", "tu_tai_tro", _PERCENT),
                    _frm("hs_vong_quay_htk", "Vòng quay hàng tồn kho", "vong_quay_hang_ton_kho", _NUMBER),
                    _frm("hs_vong_quay_phai_thu", "Vòng quay khoản phải thu", "vong_quay_phai_thu", _NUMBER),
                    _frm("hs_vong_quay_vld", "Vòng quay vốn lưu động", "vong_quay_von_luu_dong", _NUMBER),
                ),
            ),
        ),
    ),
    # A.5. Trang Phương án vay
    PageDefault(
        title="Phương án vay",
        sections=(
            SectionDefault(
                title="Nhận định phương án vay",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Tổng hợp ngắn gọn (3–4 câu) cho người quyết định khoản vay từ trang Phương án vay: mục đích vay, "
                    "tỷ lệ vốn tự có và tính hợp lý của kế hoạch doanh thu/lợi nhuận; đánh giá mức độ rõ ràng, khả thi "
                    "của nguồn trả nợ gốc và lãi; nêu rõ giả định thiếu cơ sở hoặc thông tin còn thiếu nếu có. "
                    "Không kể lại bảng; giải thích rõ căn cứ cho ô Đánh giá trụ cột."
                ),
                fields=(
                    _pillar_verdict(
                        "Không đạt: mục đích vay không rõ/không phù hợp, kế hoạch doanh thu/lợi nhuận phi thực tế so với "
                        "quá khứ hoặc không chứng minh được nguồn trả nợ. Cần làm rõ: thiếu tỷ lệ vốn tự có, giả định "
                        "tăng trưởng cao chưa đủ căn cứ hoặc thiếu chi tiết kỳ hạn trả nợ. Đạt: nhu cầu vốn hợp lý, "
                        "kế hoạch khả thi và nguồn trả nợ rõ ràng."
                    ),
                ),
            ),
            SectionDefault(
                title="Nhu cầu vốn",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Nguồn: giấy đề nghị vay vốn, phương án sử dụng vốn. Đối chiếu mục đích vay với ngành nghề "
                    "ĐKDN; nêu nếu mục đích thuộc lĩnh vực hạn chế hoặc có điều kiện."
                ),
                fields=(
                    _sys("so_tien_de_nghi", "Số tiền đề nghị vay", "los.requested_amount", _MONEY),
                    _sys("thoi_han_vay", "Thời hạn vay (tháng)", "los.loan_term_months", _NUMBER),
                    _sys("muc_dich_vay", "Mục đích vay", "los.loan_purpose", _TEXT),
                    _sys("phuong_thuc_vay", "Phương thức cấp tín dụng", "los.facility_type", _TEXT),
                    _ext("tong_nhu_cau_von", "Tổng nhu cầu vốn của phương án", _MONEY),
                    _ext("von_tu_co", "Vốn tự có tham gia", _MONEY),
                    _frm("ty_le_von_tu_co", "Vốn tự có / Tổng nhu cầu vốn", "ty_le_von_tu_co", _PERCENT),
                ),
            ),
            SectionDefault(
                title="Hiệu quả phương án",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Nguồn: phương án sử dụng vốn, kế hoạch kinh doanh. So doanh thu, lợi nhuận kế hoạch với "
                    "thực hiện năm gần nhất (KQKD năm); nêu giả định thiếu cơ sở."
                ),
                fields=(
                    _ext("doanh_thu_ke_hoach", "Doanh thu kế hoạch", _MONEY),
                    _ext("chi_phi_ke_hoach", "Tổng chi phí kế hoạch", _MONEY),
                    _ext("loi_nhuan_ke_hoach", "Lợi nhuận sau thuế kế hoạch", _MONEY),
                    _ext("vong_quay_von_ke_hoach", "Vòng quay vốn lưu động kế hoạch", _NUMBER),
                ),
            ),
            SectionDefault(
                title="Nguồn trả nợ",
                layout=AppraisalLayout.SINGLE,
                instruction="Nguồn: phương án sử dụng vốn, giấy đề nghị vay vốn.",
                fields=(
                    _ext("nguon_tra_no", "Nguồn trả nợ", _TEXT),
                    _ext("ky_han_tra_goc", "Kỳ hạn trả gốc", _TEXT),
                    _ext("ky_han_tra_lai", "Kỳ hạn trả lãi", _TEXT),
                ),
            ),
        ),
    ),
    # A.6. Trang Tài sản bảo đảm (chỉ khi has_collateral)
    PageDefault(
        title="Tài sản bảo đảm",
        show_condition=AppraisalShowCondition.HAS_COLLATERAL,
        sections=(
            SectionDefault(
                title="Nhận định tài sản bảo đảm",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Tổng hợp ngắn gọn (3–4 câu) cho người quyết định khoản vay từ trang Tài sản bảo đảm: tổng giá trị "
                    "định giá và mức độ che phủ khoản vay; nhận xét ngắn về tính pháp lý, khả năng thanh khoản và rủi ro "
                    "nếu có tài sản của bên thứ ba; nêu rõ giấy tờ hoặc căn cứ định giá còn thiếu nếu có. "
                    "Không kể lại bảng; giải thích rõ căn cứ cho ô Đánh giá trụ cột."
                ),
                fields=(
                    _pillar_verdict(
                        "Không đạt: tài sản có vướng mắc pháp lý nghiêm trọng, không đủ điều kiện nhận bảo đảm hoặc "
                        "giá trị che phủ quá thấp so với khoản vay. Cần làm rõ: thiếu chứng thư định giá/giấy tờ sở hữu, "
                        "có tài sản bên thứ ba cần kiểm tra rủi ro vay hộ hoặc thanh khoản hạn chế. Đạt: pháp lý đầy đủ, "
                        "định giá rõ ràng và mức che phủ phù hợp."
                    ),
                ),
            ),
            SectionDefault(
                title="Danh sách tài sản",
                layout=AppraisalLayout.LIST,
                instruction="Nguồn: hồ sơ tài sản bảo đảm, biên bản định giá.",
                fields=(
                    _ext("ten_tai_san", "Tài sản", _TEXT),
                    _ext(
                        "loai_tai_san",
                        "Loại",
                        _CHOICE,
                        options=(
                            "Bất động sản",
                            "Phương tiện vận tải",
                            "Máy móc thiết bị",
                            "Hàng tồn kho",
                            "Quyền đòi nợ",
                            "Khác",
                        ),
                    ),
                    _ext("chu_so_huu", "Chủ sở hữu", _TEXT),
                    _ext("giay_to_so_huu", "Giấy tờ sở hữu", _TEXT),
                    _ext("gia_tri_dinh_gia", "Giá trị định giá", _MONEY),
                    _ext("can_cu_dinh_gia", "Căn cứ định giá", _TEXT),
                ),
            ),
            SectionDefault(
                title="Giá trị bảo đảm",
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Nguồn: hồ sơ tài sản bảo đảm, biên bản định giá. Nhận xét tính pháp lý, tính thanh khoản, "
                    "rủi ro vay hộ nếu tài sản của bên thứ ba."
                ),
                fields=(
                    _ext("tong_gia_tri_tsbd", "Tổng giá trị TSBĐ", _MONEY),
                    _ext("tsbd_ben_thu_ba", "Có TSBĐ của bên thứ ba", _BOOLEAN),
                    _frm("ty_le_bao_dam", "Giá trị TSBĐ / Số tiền đề nghị vay", "ty_le_bao_dam", _PERCENT),
                ),
            ),
        ),
    ),
    # A.7. Trang Điều kiện và rủi ro
    PageDefault(
        title="Điều kiện và rủi ro",
        sections=(
            SectionDefault(
                title=OVERALL_ASSESSMENT_SECTION_TITLE,
                layout=AppraisalLayout.SINGLE,
                instruction=(
                    "Trình bày đánh giá tổng hợp để chuyên viên tự kết luận về khoản vay. Chia rõ thành 3 mục ngắn "
                    "bằng gạch đầu dòng (mỗi mục tối đa 3–4 ý, gắn số liệu và trích dẫn từ hồ sơ này):\n"
                    "1. Điểm tích cực: các căn cứ mạnh nhất ủng hộ việc cấp tín dụng.\n"
                    "2. Điểm cần lo ngại: các rủi ro, mâu thuẫn hoặc giả định đáng ngờ lớn nhất; khi hai mặt cùng "
                    "nói về một dữ kiện thì chỉ rõ chỗ mâu thuẫn.\n"
                    "3. Thông tin cần xác minh thêm: những điều mà nếu biết thêm thì quyết định có thể thay đổi.\n"
                    "Không cố làm phần tích cực và lo ngại dài bằng nhau nếu căn cứ không cân bằng. "
                    "Không đề xuất cho vay hay từ chối, không đề xuất hạn mức."
                ),
                fields=(),
            ),
            SectionDefault(
                title=CLARIFICATION_SECTION_TITLE,
                layout=AppraisalLayout.LIST,
                instruction=(
                    "Đọc kết quả các giai đoạn trước và hồ sơ gốc, tìm những điều mà người quyết định khoản vay "
                    "cần biết nhưng dễ bỏ sót khi xem từng mục riêng lẻ: số liệu không khớp nhau, giả định khó tin "
                    "so với quá khứ, diễn biến có thể làm nguồn trả nợ đến chậm hoặc không đủ. Điều quan trọng nhất "
                    "đứng trước. Trong phần nhận xét, giải thích vì sao từng điều đáng quan tâm với khoản vay này "
                    "và những cách giải thích có thể có. Chỉ nêu điều có căn cứ; hồ sơ ít vấn đề thì nêu ít, không "
                    "có thì nói không có. Với cột thứ hai (suy luận/đề xuất), dùng cùng trích dẫn nguồn với điểm "
                    "tương ứng ở cột đầu."
                ),
                fields=(
                    _ext("mo_ta_rui_ro", "Điều đáng chú ý", _TEXT),
                    _ext("bien_phap_giam_thieu", "Cần gì để làm rõ hoặc giảm rủi ro", _TEXT),
                ),
            ),
            SectionDefault(
                title="Điều kiện cấp tín dụng",
                layout=AppraisalLayout.LIST,
                instruction=(
                    "Nguồn: quy định trong kho tri thức (knowledge_base) và tài liệu hồ sơ. Đối chiếu các điều "
                    "kiện cấp tín dụng chung theo quy định trong kho tri thức với thông tin hồ sơ. Chỉ nêu đáp ứng "
                    "hay chưa, không kết luận cho vay."
                ),
                fields=(
                    _ext("dieu_kien", "Điều kiện", _TEXT),
                    _ext("dap_ung", "Đánh giá", _CHOICE, options=("Đáp ứng", "Chưa đáp ứng", "Chưa đủ thông tin")),
                    _ext("can_cu", "Căn cứ", _TEXT),
                ),
            ),
            SectionDefault(
                title=CROSS_CHECK_SECTION_TITLE,
                layout=AppraisalLayout.SINGLE,
                instruction=None,  # chỉ FORMULA, không có turn
                fields=(
                    _frm(
                        "dc_du_no_cic_bctc",
                        "Chênh lệch dư nợ CIC và vay trên BCTC",
                        "chenh_lech_du_no_cic_bctc",
                        _PERCENT,
                    ),
                    _frm(
                        "dc_dong_tien_t24_doanh_thu",
                        "Tỷ lệ dòng tiền T24 / Doanh thu BCTC",
                        "ty_le_dong_tien_t24_doanh_thu",
                        _PERCENT,
                    ),
                    _frm(
                        "dc_von_dieu_le_los_dkdn",
                        "Chênh lệch vốn điều lệ LOS và ĐKDN",
                        "chenh_lech_von_dieu_le_los_dkdn",
                        _PERCENT,
                    ),
                    _frm(
                        "dc_tai_san_nguon_von",
                        "Chênh lệch Tổng tài sản và Tổng nguồn vốn",
                        "chenh_lech_tai_san_nguon_von",
                        _PERCENT,
                    ),
                    _frm(
                        "dc_doanh_thu_ke_hoach",
                        "Tăng trưởng doanh thu kế hoạch so với thực hiện",
                        "tang_truong_doanh_thu_ke_hoach",
                        _PERCENT,
                    ),
                ),
            ),
        ),
    ),
)

