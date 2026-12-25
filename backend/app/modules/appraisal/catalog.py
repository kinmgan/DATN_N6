"""Danh mục cố định cho field SYSTEM (`source_key`), field FORMULA (`formula_key`) và kiểu dữ liệu.

Admin chọn từ dropdown lấy từ đây (không gõ tay key, không viết công thức).
Khớp mục 2.6a và 2.6c của đặc tả `appraisal-page-spec.md`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.modules.appraisal.enums import AppraisalDataType, AppraisalLayout


@dataclass(frozen=True)
class SourceKeySpec:
    key: str
    group: str  # "LOS" | "CIC" | "T24"
    label: str
    layout: AppraisalLayout  # SINGLE | LIST
    data_type: AppraisalDataType
    list_root: str | None = None  # chỉ dùng cho LIST (vd: "cic.debts", "t24.accounts")


@dataclass(frozen=True)
class FormulaKeySpec:
    key: str
    label: str
    expression: str
    source_field_codes: tuple[str, ...]
    data_type: AppraisalDataType
    requires_previous_period: bool = False
    is_cross_check: bool = False
    period_mode: Literal["same", "latest_any", "latest_annual"] = "same"


@dataclass(frozen=True)
class DataTypeSpec:
    key: AppraisalDataType
    label: str


# Danh sách `source_key` cố định (mục 2.6a)
SOURCE_KEYS: tuple[SourceKeySpec, ...] = (
    # LOS - Thông tin doanh nghiệp (SINGLE)
    SourceKeySpec("los.company_name", "LOS", "Tên doanh nghiệp", AppraisalLayout.SINGLE, AppraisalDataType.TEXT),
    SourceKeySpec("los.tax_code", "LOS", "Mã số thuế", AppraisalLayout.SINGLE, AppraisalDataType.TEXT),
    SourceKeySpec("los.company_type", "LOS", "Loại hình doanh nghiệp", AppraisalLayout.SINGLE, AppraisalDataType.TEXT),
    SourceKeySpec(
        "los.legal_representative",
        "LOS",
        "Người đại diện theo pháp luật",
        AppraisalLayout.SINGLE,
        AppraisalDataType.TEXT,
    ),
    SourceKeySpec("los.business_address", "LOS", "Địa chỉ trụ sở", AppraisalLayout.SINGLE, AppraisalDataType.TEXT),
    SourceKeySpec("los.industry", "LOS", "Ngành nghề", AppraisalLayout.SINGLE, AppraisalDataType.TEXT),
    SourceKeySpec("los.established_date", "LOS", "Ngày thành lập", AppraisalLayout.SINGLE, AppraisalDataType.DATE),
    SourceKeySpec("los.charter_capital", "LOS", "Vốn điều lệ", AppraisalLayout.SINGLE, AppraisalDataType.MONEY),
    # LOS - Khoản vay đề nghị (SINGLE)
    SourceKeySpec("los.requested_amount", "LOS", "Số tiền đề nghị vay", AppraisalLayout.SINGLE, AppraisalDataType.MONEY),
    SourceKeySpec(
        "los.loan_term_months", "LOS", "Thời hạn vay (tháng)", AppraisalLayout.SINGLE, AppraisalDataType.NUMBER
    ),
    SourceKeySpec("los.loan_purpose", "LOS", "Mục đích vay", AppraisalLayout.SINGLE, AppraisalDataType.TEXT),
    SourceKeySpec(
        "los.facility_type", "LOS", "Phương thức cấp tín dụng", AppraisalLayout.SINGLE, AppraisalDataType.TEXT
    ),
    SourceKeySpec("los.has_collateral", "LOS", "Có tài sản bảo đảm", AppraisalLayout.SINGLE, AppraisalDataType.BOOLEAN),
    # CIC - Tổng hợp (SINGLE)
    SourceKeySpec("cic.credit_score", "CIC", "Điểm tín dụng CIC", AppraisalLayout.SINGLE, AppraisalDataType.NUMBER),
    SourceKeySpec("cic.risk_group", "CIC", "Nhóm nợ CIC", AppraisalLayout.SINGLE, AppraisalDataType.TEXT),
    SourceKeySpec("cic.total_debt", "CIC", "Tổng dư nợ tại các TCTD", AppraisalLayout.SINGLE, AppraisalDataType.MONEY),
    SourceKeySpec("cic.as_of", "CIC", "Ngày báo cáo CIC", AppraisalLayout.SINGLE, AppraisalDataType.DATE),
    # CIC - Dư nợ theo TCTD (LIST)
    SourceKeySpec(
        "cic.debts.lender", "CIC", "Tổ chức tín dụng", AppraisalLayout.LIST, AppraisalDataType.TEXT, "cic.debts"
    ),
    SourceKeySpec("cic.debts.balance", "CIC", "Dư nợ", AppraisalLayout.LIST, AppraisalDataType.MONEY, "cic.debts"),
    SourceKeySpec("cic.debts.group", "CIC", "Nhóm nợ", AppraisalLayout.LIST, AppraisalDataType.TEXT, "cic.debts"),
    SourceKeySpec(
        "cic.debts.facility_type", "CIC", "Loại khoản vay", AppraisalLayout.LIST, AppraisalDataType.TEXT, "cic.debts"
    ),
    SourceKeySpec(
        "cic.debts.maturity_to", "CIC", "Ngày đáo hạn", AppraisalLayout.LIST, AppraisalDataType.DATE, "cic.debts"
    ),
    # T24 - Tổng hợp (SINGLE)
    SourceKeySpec("t24.total_balance", "T24", "Tổng số dư tài khoản", AppraisalLayout.SINGLE, AppraisalDataType.MONEY),
    SourceKeySpec(
        "t24.total_credit_12m", "T24", "Tổng ghi có 12 tháng", AppraisalLayout.SINGLE, AppraisalDataType.MONEY
    ),
    SourceKeySpec("t24.total_debit_12m", "T24", "Tổng ghi nợ 12 tháng", AppraisalLayout.SINGLE, AppraisalDataType.MONEY),
    # T24 - Danh sách tài khoản (LIST)
    SourceKeySpec(
        "t24.accounts.account_no",
        "T24",
        "Số tài khoản",
        AppraisalLayout.LIST,
        AppraisalDataType.TEXT,
        "t24.accounts",
    ),
    SourceKeySpec(
        "t24.accounts.balance", "T24", "Số dư tài khoản", AppraisalLayout.LIST, AppraisalDataType.MONEY, "t24.accounts"
    ),
    SourceKeySpec(
        "t24.accounts.currency", "T24", "Loại tiền", AppraisalLayout.LIST, AppraisalDataType.TEXT, "t24.accounts"
    ),
)

SOURCE_KEYS_BY_KEY: dict[str, SourceKeySpec] = {s.key: s for s in SOURCE_KEYS}


# Danh sách `formula_key` cố định (mục 2.6c)
FORMULA_KEYS: tuple[FormulaKeySpec, ...] = (
    FormulaKeySpec(
        "tang_truong_doanh_thu",
        "Tốc độ tăng trưởng doanh thu",
        "= (Doanh thu thuần kỳ này − kỳ trước) / kỳ trước",
        ("doanh_thu_thuan",),
        AppraisalDataType.PERCENT,
        requires_previous_period=True,
    ),
    FormulaKeySpec(
        "tang_truong_loi_nhuan",
        "Tốc độ tăng trưởng lợi nhuận",
        "= (Lợi nhuận sau thuế kỳ này − kỳ trước) / kỳ trước",
        ("loi_nhuan_sau_thue",),
        AppraisalDataType.PERCENT,
        requires_previous_period=True,
    ),
    FormulaKeySpec(
        "ros",
        "LNST / Doanh thu thuần",
        "= Lợi nhuận sau thuế / Doanh thu thuần",
        ("loi_nhuan_sau_thue", "doanh_thu_thuan"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "roe",
        "LNST / Vốn chủ sở hữu",
        "= Lợi nhuận sau thuế / Vốn chủ sở hữu",
        ("loi_nhuan_sau_thue", "von_chu_so_huu"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "roa",
        "LNST / Tổng tài sản",
        "= Lợi nhuận sau thuế / Tổng tài sản",
        ("loi_nhuan_sau_thue", "tong_tai_san"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "bien_loi_nhuan_gop",
        "Lợi nhuận gộp / Doanh thu",
        "= Lợi nhuận gộp / Doanh thu thuần",
        ("loi_nhuan_gop", "doanh_thu_thuan"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "ty_le_chi_phi",
        "(CP bán hàng + CP quản lý) / Doanh thu",
        "= (Chi phí bán hàng + Chi phí quản lý DN) / Doanh thu thuần",
        ("chi_phi_ban_hang", "chi_phi_quan_ly", "doanh_thu_thuan"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "thanh_toan_ngan_han",
        "Khả năng thanh toán ngắn hạn",
        "= Tài sản ngắn hạn / Nợ ngắn hạn",
        ("tai_san_ngan_han", "no_ngan_han"),
        AppraisalDataType.NUMBER,
    ),
    FormulaKeySpec(
        "he_so_no",
        "Hệ số nợ",
        "= Nợ phải trả / Tổng tài sản",
        ("no_phai_tra", "tong_tai_san"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "don_bay",
        "Hệ số đòn bẩy",
        "= Nợ phải trả / Vốn chủ sở hữu",
        ("no_phai_tra", "von_chu_so_huu"),
        AppraisalDataType.NUMBER,
    ),
    FormulaKeySpec(
        "tu_tai_tro",
        "Tỷ suất tự tài trợ",
        "= Vốn chủ sở hữu / Tổng nguồn vốn",
        ("von_chu_so_huu", "tong_nguon_von"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "vong_quay_hang_ton_kho",
        "Vòng quay hàng tồn kho",
        "= Giá vốn hàng bán / Hàng tồn kho",
        ("gia_von_hang_ban", "hang_ton_kho"),
        AppraisalDataType.NUMBER,
    ),
    FormulaKeySpec(
        "vong_quay_phai_thu",
        "Vòng quay khoản phải thu",
        "= Doanh thu thuần / Các khoản phải thu ngắn hạn",
        ("doanh_thu_thuan", "phai_thu_ngan_han"),
        AppraisalDataType.NUMBER,
    ),
    FormulaKeySpec(
        "vong_quay_von_luu_dong",
        "Vòng quay vốn lưu động",
        "= Doanh thu thuần / Tài sản ngắn hạn",
        ("doanh_thu_thuan", "tai_san_ngan_han"),
        AppraisalDataType.NUMBER,
    ),
    FormulaKeySpec(
        "ty_le_von_tu_co",
        "Vốn tự có / Tổng nhu cầu vốn",
        "= Vốn tự có tham gia / Tổng nhu cầu vốn của phương án",
        ("von_tu_co", "tong_nhu_cau_von"),
        AppraisalDataType.PERCENT,
    ),
    FormulaKeySpec(
        "ty_le_bao_dam",
        "Giá trị TSBĐ / Số tiền đề nghị vay",
        "= Tổng giá trị TSBĐ / Số tiền đề nghị vay",
        ("tong_gia_tri_tsbd", "so_tien_de_nghi"),
        AppraisalDataType.PERCENT,
    ),
    # Đối chiếu chéo giữa các nguồn (compute-on-read, tự gắn cờ cảnh báo khi vượt ngưỡng)
    FormulaKeySpec(
        "chenh_lech_du_no_cic_bctc",
        "Chênh lệch dư nợ CIC và vay trên BCTC",
        "= (Tổng dư nợ CIC − (Vay ngắn hạn + Vay dài hạn)) / (Vay ngắn hạn + Vay dài hạn)",
        ("tong_du_no_cic", "vay_ngan_han", "vay_dai_han"),
        AppraisalDataType.PERCENT,
        is_cross_check=True,
        period_mode="latest_any",
    ),
    FormulaKeySpec(
        "ty_le_dong_tien_t24_doanh_thu",
        "Tỷ lệ dòng tiền T24 / Doanh thu BCTC",
        "= Doanh số ghi có 12 tháng (T24) / Doanh thu thuần (năm gần nhất)",
        ("doanh_so_ghi_co_12t", "doanh_thu_thuan"),
        AppraisalDataType.PERCENT,
        is_cross_check=True,
        period_mode="latest_annual",
    ),
    FormulaKeySpec(
        "chenh_lech_von_dieu_le_los_dkdn",
        "Chênh lệch vốn điều lệ LOS và ĐKDN",
        "= (Vốn điều lệ LOS − Vốn điều lệ ĐKDN) / Vốn điều lệ ĐKDN",
        ("von_dieu_le_los", "von_dieu_le_dkdn"),
        AppraisalDataType.PERCENT,
        is_cross_check=True,
        period_mode="same",
    ),
    FormulaKeySpec(
        "chenh_lech_tai_san_nguon_von",
        "Chênh lệch Tổng tài sản và Tổng nguồn vốn",
        "= (Tổng tài sản − Tổng nguồn vốn) / Tổng tài sản",
        ("tong_tai_san", "tong_nguon_von"),
        AppraisalDataType.PERCENT,
        is_cross_check=True,
        period_mode="latest_any",
    ),
    FormulaKeySpec(
        "tang_truong_doanh_thu_ke_hoach",
        "Tăng trưởng doanh thu kế hoạch so với thực hiện",
        "= (Doanh thu kế hoạch − Doanh thu thuần) / Doanh thu thuần",
        ("doanh_thu_ke_hoach", "doanh_thu_thuan"),
        AppraisalDataType.PERCENT,
        is_cross_check=True,
        period_mode="latest_annual",
    ),
)

FORMULA_KEYS_BY_KEY: dict[str, FormulaKeySpec] = {f.key: f for f in FORMULA_KEYS}

# Kiểu dữ liệu hợp lệ cho field FORMULA (kết quả luôn là số hoặc %)
FORMULA_DATA_TYPES: frozenset[AppraisalDataType] = frozenset({AppraisalDataType.PERCENT, AppraisalDataType.NUMBER})


DATA_TYPES: tuple[DataTypeSpec, ...] = (
    DataTypeSpec(AppraisalDataType.MONEY, "Tiền (VNĐ)"),
    DataTypeSpec(AppraisalDataType.PERCENT, "Phần trăm (%)"),
    DataTypeSpec(AppraisalDataType.NUMBER, "Số"),
    DataTypeSpec(AppraisalDataType.TEXT, "Chữ"),
    DataTypeSpec(AppraisalDataType.DATE, "Ngày"),
    DataTypeSpec(AppraisalDataType.BOOLEAN, "Có / Không"),
    DataTypeSpec(AppraisalDataType.CHOICE, "Lựa chọn"),
)


# Field COMMENTARY tự tạo cho mỗi section
COMMENTARY_FIELD_CODE = "nhan_xet"
COMMENTARY_FIELD_NAME = "Nhận xét"

