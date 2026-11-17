r"""Script nạp dữ liệu Chunks & Quy định Tín dụng Nội bộ (Phase 1 Demo Scenarios) vào PostgreSQL.

Thiết kế Idempotent 100%:
  - Sử dụng UUID cố định và `content_hash` SHA-256 cố định cho mọi bản ghi.
  - Có thể chạy lại nhiều lần mà không gây lỗi trùng khóa (`UNIQUE` / `PRIMARY KEY`).
  - Phục vụ kiểm thử tích hợp và Demo End-to-End 5 công cụ điều tra của Agent:
      1. Kho Quy định Tín dụng Nội bộ (`knowledge_categories` -> `knowledge_documents` -> `document_contents` -> `knowledge_document_versions` -> `document_chunks`).
      2. Workspace 1 — Công ty Cổ phần Thép Hoà Bình (`e19f2cac-ffeb-4940-b7f4-4927658ba9c7`):
         - Giấy phép ĐKKD (`ee1b0149-8cd5-4bdb-8a7a-0a08c0599df6`)
         - Báo cáo tài chính 2025 (`6a3d59cc-a113-4bbd-b0ad-ffbf9c9a32f6`)
         - Tờ trình đề nghị cấp tín dụng & Định giá TSBĐ (`11111111-0000-4000-8000-000000000030`)
      3. Workspace 2 — Công ty TNHH Thực phẩm Sao Mai (`82453cf5-31b2-4c6f-bbce-2c180257dee2`):
         - Tờ trình đề nghị cấp tín dụng (`1431ee01-128c-4eed-b701-754c5c067379`)

Cách chạy:
  `.\.venv\Scripts\python.exe scripts\seed_phase1_demo_chunks.py`
"""

from __future__ import annotations

import asyncio
import hashlib
import sys
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.enums import DocumentProcessingStatus  # noqa: E402
from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.knowledge.models import (  # noqa: E402
    DocumentChunk,
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.workspace.models import SourceDocument, Workspace  # noqa: E402


def _sha256_hex(seed_key: str) -> str:
    """Sinh chuỗi SHA-256 64 ký tự cố định từ khóa định danh."""
    return hashlib.sha256(seed_key.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class ChunkSpec:
    chunk_id: uuid.UUID
    page_number: int
    paragraph_index: int
    chunk_text: str


@dataclass(frozen=True, slots=True)
class WorkspaceDocSpec:
    doc_id: uuid.UUID
    application_id: uuid.UUID
    workspace_id: uuid.UUID
    source_url: str
    doc_title: str
    document_type: str
    content_id: uuid.UUID
    content_seed_key: str
    raw_storage_uri: str
    file_size_bytes: int
    page_count: int
    chunks: tuple[ChunkSpec, ...]


# ============================================================================
# 1. ĐẶC TẢ DỮ LIỆU QUY ĐỊNH TÍN DỤNG NỘI BỘ (KNOWLEDGE BASE)
# ============================================================================
KNOWLEDGE_CATEGORY_ID = uuid.UUID("90000000-0000-4000-8000-000000000001")
KNOWLEDGE_CATEGORY_TITLE = "Chính sách & Quy định Tín dụng Doanh nghiệp"

KNOWLEDGE_DOC_ID = uuid.UUID("90000000-0000-4000-8000-000000000002")
KNOWLEDGE_CONTENT_ID = uuid.UUID("90000000-0000-4000-8000-000000000003")
KNOWLEDGE_VERSION_ID = uuid.UUID("90000000-0000-4000-8000-000000000004")
KNOWLEDGE_DOC_TITLE = "Quy định Chính sách Cấp tín dụng Doanh nghiệp Nội bộ 2025 (QĐ-TD-2025)"

KNOWLEDGE_CHUNKS: tuple[ChunkSpec, ...] = (
    ChunkSpec(
        chunk_id=uuid.UUID("90000000-0000-4000-8000-000000000101"),
        page_number=1,
        paragraph_index=0,
        chunk_text=(
            "Điều 5. Điều kiện về Lịch sử Tín dụng (CIC) và Kỷ luật Trả nợ Nội bộ (T24): "
            "(1) Ngân hàng tuyệt đối không cấp tín dụng mới (bao gồm cả cho vay có tài sản bảo đảm và tín chấp) "
            "đối với khách hàng doanh nghiệp đang có nợ từ Nhóm 2 (Nợ cần chú ý) trở lên tại bất kỳ tổ chức tín dụng "
            "(TCTD) nào trên hệ thống CIC hoặc đang phát sinh số ngày quá hạn nội bộ trên hệ thống Core Banking T24 "
            "(overdue_days > 0). "
            "(2) Trường hợp khách hàng có từ 04 (bốn) TCTD trở lên tra cứu thông tin CIC trong vòng 60 ngày gần nhất "
            "(credit_inquiries_last_60_days >= 4), chuyên viên thẩm định bắt buộc phải ghi nhận cảnh báo rủi ro gom vốn "
            "(Credit Stacking) và yêu cầu khách hàng giải trình toàn bộ các khoản vay mới phát sinh cuối kỳ chưa kịp "
            "phản ánh trên Báo cáo tài chính (BCTC)."
        ),
    ),
    ChunkSpec(
        chunk_id=uuid.UUID("90000000-0000-4000-8000-000000000102"),
        page_number=2,
        paragraph_index=0,
        chunk_text=(
            "Điều 8. Giới hạn Tỷ lệ Cấp tín dụng trên Giá trị Tài sản bảo đảm (LTV) và Năng lực Vốn tự có: "
            "(1) Đối với tài sản bảo đảm là Nhà xưởng và Máy móc thiết bị dây chuyền sản xuất tại Khu công nghiệp, "
            "tỷ lệ cho vay tối đa trên giá trị định giá độc lập (LTV tối đa) là 70% (tức hạn mức cấp tín dụng mới "
            "không vượt quá 70% giá trị định giá tài sản bảo đảm). "
            "(2) Về năng lực vốn chủ sở hữu: nếu vốn góp thực tế của chủ sở hữu trên BCTC thấp hơn vốn điều lệ đăng ký "
            "trên Giấy chứng nhận đăng ký doanh nghiệp (ĐKKD), đặc biệt khi tỷ lệ góp vốn thực tế đạt dưới 80% vốn "
            "điều lệ đăng ký, chuyên viên thẩm định bắt buộc phải ghi nhận cảnh báo rủi ro thiếu hụt vốn tự có và "
            "yêu cầu cam kết lộ trình góp bổ sung vốn."
        ),
    ),
    ChunkSpec(
        chunk_id=uuid.UUID("90000000-0000-4000-8000-000000000103"),
        page_number=3,
        paragraph_index=0,
        chunk_text=(
            "Điều 11. Yêu cầu về Dòng tiền Hoạt động qua Tài khoản T24 và Đòn bẩy Tài chính: "
            "(1) Tổng doanh số ghi Có thực tế trong 12 tháng gần nhất (credit_turnover_12m) qua tài khoản thanh toán "
            "CASA tại Ngân hàng trên hệ thống Core Banking T24 tối thiểu phải đạt từ 30% doanh thu thuần năm gần nhất "
            "trên BCTC trở lên. Trường hợp tỷ lệ dòng tiền qua tài khoản T24 đạt dưới 30% doanh thu thuần, chuyên viên "
            "thẩm định phải đề xuất điều kiện tiên quyết bắt buộc khách hàng cam kết chuyển tối thiểu 50% dòng tiền "
            "thu bán hàng về tài khoản tại Ngân hàng. "
            "(2) Hệ số Nợ phải trả trên Vốn chủ sở hữu thực góp (D/E) không vượt quá 3,0 lần."
        ),
    ),
)

# ============================================================================
# 2. ĐẶC TẢ DỮ LIỆU TÀI LIỆU HỒ SƠ VAY (WORKSPACE 1 & WORKSPACE 2)
# ============================================================================
WS1_ID = uuid.UUID("e19f2cac-ffeb-4940-b7f4-4927658ba9c7")
APP1_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")

WS2_ID = uuid.UUID("82453cf5-31b2-4c6f-bbce-2c180257dee2")
APP2_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")

WORKSPACE_DOCS: tuple[WorkspaceDocSpec, ...] = (
    # --- Workspace 1: Công ty Cổ phần Thép Hoà Bình ---
    WorkspaceDocSpec(
        doc_id=uuid.UUID("ee1b0149-8cd5-4bdb-8a7a-0a08c0599df6"),
        application_id=APP1_ID,
        workspace_id=WS1_ID,
        source_url="dms://DOC-0002",
        doc_title="Giấy phép ĐKKD",
        document_type="giấy phép ĐKKD",
        content_id=uuid.UUID("11111111-0000-4000-8000-000000000001"),
        content_seed_key="phase1-ws1-doc-dkkd-thep-hoa-binh",
        raw_storage_uri="minio://credit-docs/ws1/DOC-0002-DKKD.pdf",
        file_size_bytes=210000,
        page_count=2,
        chunks=(
            ChunkSpec(
                chunk_id=uuid.UUID("11111111-0000-4000-8000-000000000101"),
                page_number=1,
                paragraph_index=0,
                chunk_text=(
                    "GIẤY CHỨNG NHẬN ĐĂNG KÝ DOANH NGHIỆP CÔNG TY CỔ PHẦN (Đăng ký thay đổi lần thứ 8). "
                    "Mã số doanh nghiệp (Mã số thuế): 0101234567. "
                    "Tên công ty: CÔNG TY CỔ PHẦN THÉP HOÀ BÌNH. "
                    "Địa chỉ trụ sở chính: Khu công nghiệp Phố Nối A, Tỉnh Hưng Yên. "
                    "Người đại diện theo pháp luật: Ông NGUYỄN VĂN AN - Chức danh: Tổng Giám đốc. "
                    "Vốn điều lệ đăng ký: 250.000.000.000 đồng (250 tỷ VND - Hai trăm năm mươi tỷ đồng chẵn). "
                    "Ngành nghề kinh doanh chính: Sản xuất sắt, thép, gang và kinh doanh phôi thép xây dựng."
                ),
            ),
        ),
    ),
    WorkspaceDocSpec(
        doc_id=uuid.UUID("6a3d59cc-a113-4bbd-b0ad-ffbf9c9a32f6"),
        application_id=APP1_ID,
        workspace_id=WS1_ID,
        source_url="dms://DOC-0001",
        doc_title="Báo cáo tài chính 2025",
        document_type="báo cáo tài chính",
        content_id=uuid.UUID("11111111-0000-4000-8000-000000000002"),
        content_seed_key="phase1-ws1-doc-bctc-2025-thep-hoa-binh",
        raw_storage_uri="minio://credit-docs/ws1/DOC-0001-BCTC-2025.pdf",
        file_size_bytes=980000,
        page_count=15,
        chunks=(
            ChunkSpec(
                chunk_id=uuid.UUID("11111111-0000-4000-8000-000000000201"),
                page_number=3,
                paragraph_index=0,
                chunk_text=(
                    "BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH NĂM 2025 (Đơn vị: Công ty Cổ phần Thép Hoà Bình - "
                    "MST: 0101234567): "
                    "(1) Doanh thu thuần về bán hàng và cung cấp dịch vụ năm 2025 đạt 520.000.000.000 đồng "
                    "(520 tỷ VND), tăng 25% so với năm 2024 (năm 2024 đạt 416.000.000.000 đồng / 416 tỷ VND). "
                    "(2) Giá vốn hàng bán năm 2025 là 468.000.000.000 đồng (468 tỷ VND); Lợi nhuận gộp đạt "
                    "52.000.000.000 đồng (52 tỷ VND). "
                    "(3) Lợi nhuận thuần từ hoạt động kinh doanh trước thuế đạt 32.500.000.000 đồng; "
                    "Lợi nhuận sau thuế thu nhập doanh nghiệp năm 2025 đạt 26.000.000.000 đồng (26 tỷ VND)."
                ),
            ),
            ChunkSpec(
                chunk_id=uuid.UUID("11111111-0000-4000-8000-000000000202"),
                page_number=8,
                paragraph_index=0,
                chunk_text=(
                    "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025 & THUYẾT MINH KHOẢN MỤC VAY NỢ "
                    "(Công ty Cổ phần Thép Hoà Bình): "
                    "Tổng cộng Tài sản tại ngày 31/12/2025 là 540.000.000.000 đồng (540 tỷ VND). "
                    "Tổng Nợ phải trả là 360.000.000.000 đồng (360 tỷ VND), bao gồm phải trả người bán và vay ngân hàng. "
                    "Tại Thuyết minh số 15 - Vay và nợ thuê tài chính ngắn hạn: Tổng dư nợ vay ngân hàng khai báo trên "
                    "Báo cáo tài chính (BCTC) năm 2025 tại ngày 31/12/2025 là 150.000.000.000 đồng (150 tỷ VND), "
                    "chi tiết gồm: (a) Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank - CN Sở Giao Dịch): dư nợ "
                    "90.000.000.000 đồng (90 tỷ VND); (b) Ngân hàng TMCP Đầu tư và Phát triển Việt Nam "
                    "(BIDV - CN Hà Thành): dư nợ 60.000.000.000 đồng (60 tỷ VND). "
                    "Lưu ý: BCTC tự lập này chưa ghi nhận khoản vay ngắn hạn 60.000.000.000 đồng (60 tỷ VND) "
                    "mới giải ngân ngày 20/12/2025 tại Techcombank."
                ),
            ),
            ChunkSpec(
                chunk_id=uuid.UUID("11111111-0000-4000-8000-000000000203"),
                page_number=12,
                paragraph_index=0,
                chunk_text=(
                    "THUYẾT MINH SỐ 21 - VỐN CHỦ SỞ HỮU TẠI NGÀY 31/12/2025 (Công ty Cổ phần Thép Hoà Bình): "
                    "Theo Giấy chứng nhận đăng ký doanh nghiệp thay đổi lần thứ 8, Vốn điều lệ đăng ký của Công ty là "
                    "250.000.000.000 đồng (250 tỷ VND). Tuy nhiên, theo sổ kế toán và biên bản kiểm quỹ vốn tại ngày "
                    "31/12/2025, Vốn góp thực tế của chủ sở hữu (vốn điều lệ thực góp) là 180.000.000.000 đồng "
                    "(180 tỷ VND), đạt tỷ lệ 72% so với vốn điều lệ đăng ký; các cổ đông sáng lập còn thiếu chưa góp đủ "
                    "70.000.000.000 đồng (70 tỷ VND). Tổng Vốn chủ sở hữu tại ngày 31/12/2025 là "
                    "180.000.000.000 đồng (180 tỷ VND)."
                ),
            ),
        ),
    ),
    WorkspaceDocSpec(
        doc_id=uuid.UUID("11111111-0000-4000-8000-000000000030"),
        application_id=APP1_ID,
        workspace_id=WS1_ID,
        source_url="dms://DOC-0001B",
        doc_title="Tờ trình thẩm định & Phương án vay vốn 2026",
        document_type="tờ trình",
        content_id=uuid.UUID("11111111-0000-4000-8000-000000000003"),
        content_seed_key="phase1-ws1-doc-to-trinh-tsbd-2026-thep-hoa-binh",
        raw_storage_uri="minio://credit-docs/ws1/DOC-0001B-To-Trinh-TSBD.pdf",
        file_size_bytes=340000,
        page_count=4,
        chunks=(
            ChunkSpec(
                chunk_id=uuid.UUID("11111111-0000-4000-8000-000000000301"),
                page_number=2,
                paragraph_index=0,
                chunk_text=(
                    "TỜ TRÌNH ĐỀ NGHỊ CẤP TÍN DỤNG & BIÊN BẢN ĐỊNH GIÁ TÀI SẢN BẢO ĐẢM NĂM 2026 "
                    "(Khách hàng: Công ty Cổ phần Thép Hoà Bình - MST: 0101234567 - Mã CIF: CIF000001): "
                    "(1) Phương án vay vốn: Đề nghị cấp hạn mức tín dụng ngắn hạn số tiền 80.000.000.000 đồng "
                    "(80 tỷ VND), thời hạn duy trì hạn mức 36 tháng, mục đích bổ sung vốn lưu động mua phôi thép "
                    "phục vụ các hợp đồng cung ứng thép xây dựng năm 2026. "
                    "(2) Tài sản bảo đảm (TSBĐ): Thế chấp tài sản gắn liền với đất và máy móc thiết bị là "
                    "'Nhà xưởng & Dây chuyền cán thép tại KCN Phố Nối A, Hưng Yên' (Mã tài sản trên T24: COL-HB-001). "
                    "Theo Chứng thư thẩm định giá độc lập tháng 01/2026, tổng giá trị định giá của Tài sản bảo đảm là "
                    "120.000.000.000 đồng (120 tỷ VND). Tỷ lệ khoản vay đề nghị (80 tỷ VND) trên giá trị định giá TSBĐ "
                    "(120 tỷ VND) tương ứng LTV đề xuất khoảng 66,67% (nằm trong trần LTV tối đa 70% tương đương "
                    "84.000.000.000 đồng / 84 tỷ VND)."
                ),
            ),
        ),
    ),
    # --- Workspace 2: Công ty TNHH Thực phẩm Sao Mai ---
    WorkspaceDocSpec(
        doc_id=uuid.UUID("1431ee01-128c-4eed-b701-754c5c067379"),
        application_id=APP2_ID,
        workspace_id=WS2_ID,
        source_url="dms://DOC-0003",
        doc_title="Tờ trình đề nghị cấp tín dụng",
        document_type="tờ trình",
        content_id=uuid.UUID("22222222-0000-4000-8000-000000000001"),
        content_seed_key="phase1-ws2-doc-to-trinh-thuc-pham-sao-mai",
        raw_storage_uri="minio://credit-docs/ws2/DOC-0003-To-Trinh.pdf",
        file_size_bytes=280000,
        page_count=3,
        chunks=(
            ChunkSpec(
                chunk_id=uuid.UUID("22222222-0000-4000-8000-000000000101"),
                page_number=1,
                paragraph_index=0,
                chunk_text=(
                    "TỜ TRÌNH ĐỀ NGHỊ CẤP TÍN DỤNG NĂM 2026 (Khách hàng: Công ty TNHH Thực phẩm Sao Mai - "
                    "MST: 0309876543 - Mã CIF: CIF000002): "
                    "Doanh nghiệp đề nghị vay món số tiền 15.000.000.000 đồng (15 tỷ VND), thời hạn vay 12 tháng, "
                    "mục đích đầu tư dây chuyền đóng gói thực phẩm tự động. "
                    "Hình thức bảo đảm tiền vay: Cho vay không có tài sản bảo đảm (tín chấp hoàn toàn, "
                    "has_collateral = false). Trên tờ trình, doanh nghiệp tự kê khai vốn điều lệ 40.000.000.000 đồng "
                    "(40 tỷ VND), doanh thu thuần năm 2025 đạt 45.000.000.000 đồng (45 tỷ VND), và tự cam kết hiện "
                    "không có nợ quá hạn tại các tổ chức tín dụng khác (cần đối chiếu thực tế trên hệ thống CIC "
                    "theo MST 0309876543)."
                ),
            ),
        ),
    ),
)


async def _upsert_document_content(
    session: AsyncSession,
    *,
    content_id: uuid.UUID,
    seed_key: str,
    raw_storage_uri: str,
    file_size_bytes: int,
    page_count: int,
) -> DocumentContent:
    """Tạo hoặc cập nhật `DocumentContent` ở trạng thái `INDEXED` (idempotent)."""
    content_hash = _sha256_hex(seed_key)
    content = await session.get(DocumentContent, content_id)
    if content is None:
        content = await session.scalar(
            select(DocumentContent).where(DocumentContent.content_hash == content_hash)
        )
    if content is None:
        content = DocumentContent(
            content_id=content_id,
            content_hash=content_hash,
            mime_type="application/pdf",
            raw_storage_uri=raw_storage_uri,
            file_size_bytes=file_size_bytes,
            page_count=page_count,
            status=DocumentProcessingStatus.INDEXED,
            text_ocr_uri=f"{raw_storage_uri}.ocr.txt",
        )
        session.add(content)
    else:
        content.content_hash = content_hash
        content.mime_type = "application/pdf"
        content.raw_storage_uri = raw_storage_uri
        content.file_size_bytes = file_size_bytes
        content.page_count = page_count
        content.status = DocumentProcessingStatus.INDEXED
        content.text_ocr_uri = f"{raw_storage_uri}.ocr.txt"
    await session.flush()
    return content


async def _upsert_chunks(
    session: AsyncSession,
    *,
    content_id: uuid.UUID,
    chunks: tuple[ChunkSpec, ...],
) -> int:
    """Tạo hoặc cập nhật danh sách `DocumentChunk` gắn với `content_id` (idempotent)."""
    upserted = 0
    for spec in chunks:
        chunk = await session.get(DocumentChunk, spec.chunk_id)
        if chunk is None:
            chunk = DocumentChunk(
                chunk_id=spec.chunk_id,
                content_id=content_id,
                chunk_text=spec.chunk_text,
                page_number=spec.page_number,
                paragraph_index=spec.paragraph_index,
                bounding_boxes=None,
                embedding=None,
                embedding_model=None,
                embedding_dim=None,
            )
            session.add(chunk)
        else:
            chunk.content_id = content_id
            chunk.chunk_text = spec.chunk_text
            chunk.page_number = spec.page_number
            chunk.paragraph_index = spec.paragraph_index
            chunk.embedding = None
            chunk.embedding_model = None
            chunk.embedding_dim = None
        upserted += 1
    await session.flush()
    return upserted


async def seed_knowledge_policy(session: AsyncSession) -> int:
    """Nạp văn bản Quy định Chính sách Cấp tín dụng Doanh nghiệp Nội bộ 2025 (QĐ-TD-2025)."""
    category = await session.get(KnowledgeCategory, KNOWLEDGE_CATEGORY_ID)
    if category is None:
        category = KnowledgeCategory(
            knowledge_category_id=KNOWLEDGE_CATEGORY_ID,
            title=KNOWLEDGE_CATEGORY_TITLE,
        )
        session.add(category)
    else:
        category.title = KNOWLEDGE_CATEGORY_TITLE
    await session.flush()

    kdoc = await session.get(KnowledgeDocument, KNOWLEDGE_DOC_ID)
    if kdoc is None:
        kdoc = KnowledgeDocument(
            doc_id=KNOWLEDGE_DOC_ID,
            knowledge_category_id=category.knowledge_category_id,
        )
        session.add(kdoc)
    else:
        kdoc.knowledge_category_id = category.knowledge_category_id
    await session.flush()

    content = await _upsert_document_content(
        session,
        content_id=KNOWLEDGE_CONTENT_ID,
        seed_key="phase1-knowledge-qd-td-2025-v1",
        raw_storage_uri="minio://credit-docs/knowledge/QD-TD-2025.pdf",
        file_size_bytes=450000,
        page_count=3,
    )

    kver = await session.get(KnowledgeDocumentVersion, KNOWLEDGE_VERSION_ID)
    if kver is None:
        kver = await session.scalar(
            select(KnowledgeDocumentVersion).where(
                KnowledgeDocumentVersion.knowledge_document_id == kdoc.doc_id,
                KnowledgeDocumentVersion.version_number == 1,
            )
        )
    if kver is None:
        kver = KnowledgeDocumentVersion(
            version_id=KNOWLEDGE_VERSION_ID,
            knowledge_document_id=kdoc.doc_id,
            content_id=content.content_id,
            version_number=1,
            title=KNOWLEDGE_DOC_TITLE,
            effective_date=date(2025, 1, 1),
            expiry_date=None,
        )
        session.add(kver)
    else:
        kver.content_id = content.content_id
        kver.title = KNOWLEDGE_DOC_TITLE
        kver.effective_date = date(2025, 1, 1)
        kver.expiry_date = None
    await session.flush()

    return await _upsert_chunks(
        session,
        content_id=content.content_id,
        chunks=KNOWLEDGE_CHUNKS,
    )


async def seed_workspace_documents(session: AsyncSession) -> tuple[int, int]:
    """Liên kết `DocumentContent` và nạp `DocumentChunk` cho Workspace 1 & Workspace 2."""
    docs_count = 0
    chunks_count = 0

    for spec in WORKSPACE_DOCS:
        # Đảm bảo Workspace mục tiêu tồn tại trong DB; nếu DB lấy theo credit_application_id có UUID khác thì phân giải linh hoạt
        ws = await session.get(Workspace, spec.workspace_id)
        if ws is None:
            ws = await session.scalar(
                select(Workspace).where(Workspace.credit_application_id == spec.application_id)
            )
        target_ws_id = ws.workspace_id if ws is not None else None

        content = await _upsert_document_content(
            session,
            content_id=spec.content_id,
            seed_key=spec.content_seed_key,
            raw_storage_uri=spec.raw_storage_uri,
            file_size_bytes=spec.file_size_bytes,
            page_count=spec.page_count,
        )

        # Tìm SourceDocument theo doc_id hoặc (application_id, source_url)
        src_doc = await session.get(SourceDocument, spec.doc_id)
        if src_doc is None:
            src_doc = await session.scalar(
                select(SourceDocument).where(
                    SourceDocument.application_id == spec.application_id,
                    SourceDocument.source_url == spec.source_url,
                )
            )

        if src_doc is None:
            src_doc = SourceDocument(
                doc_id=spec.doc_id,
                application_id=spec.application_id,
                workspace_id=target_ws_id,
                content_id=content.content_id,
                doc_title=spec.doc_title,
                document_type=spec.document_type,
                source_url=spec.source_url,
            )
            session.add(src_doc)
        else:
            if target_ws_id is not None:
                src_doc.workspace_id = target_ws_id
            src_doc.content_id = content.content_id
            src_doc.doc_title = spec.doc_title
            src_doc.document_type = spec.document_type

        await session.flush()
        docs_count += 1
        chunks_count += await _upsert_chunks(
            session,
            content_id=content.content_id,
            chunks=spec.chunks,
        )

    return docs_count, chunks_count


async def main() -> None:
    try:
        async with session_scope() as session:
            kn_chunks = await seed_knowledge_policy(session)
            ws_docs, ws_chunks = await seed_workspace_documents(session)
        print(
            "✓ Đã nạp thành công dữ liệu kịch bản Phase 1 vào PostgreSQL:\n"
            f"  - Kho quy định nội bộ (Knowledge): 1 văn bản (QĐ-TD-2025), {kn_chunks} chunks.\n"
            f"  - Hồ sơ vay (Workspace 1 & Workspace 2): {ws_docs} tài liệu (INDEXED), {ws_chunks} chunks."
        )
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
