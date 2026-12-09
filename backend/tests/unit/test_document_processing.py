import fitz  # PyMuPDF
import pytest

from app.core.exceptions import UnsupportedDocumentError
from app.infrastructure.document_processing.chunker import chunk_blocks
from app.infrastructure.document_processing.ocr import OcrBlock, get_ocr_engine


def _block(page, idx, text):
    return OcrBlock(page_number=page, paragraph_index=idx, text=text, bbox={"x0": 0, "y0": 0, "x1": 1, "y1": 1})


def test_chunker_groups_within_page_and_keeps_provenance():
    blocks = [_block(1, 0, "a" * 50), _block(1, 1, "b" * 50), _block(2, 0, "c" * 50)]
    chunks = chunk_blocks(blocks, max_chars=200, overlap_chars=20)
    assert [c.page_number for c in chunks] == [1, 2]  # không gộp qua trang
    assert chunks[0].paragraph_index == 0 and len(chunks[0].bounding_boxes) == 2


def test_chunker_splits_long_block_with_overlap():
    chunks = chunk_blocks([_block(3, 7, "x" * 1000)], max_chars=400, overlap_chars=100)
    assert len(chunks) == 4 and all(len(c.text) <= 400 for c in chunks)
    assert all(c.page_number == 3 and c.paragraph_index == 7 for c in chunks)


async def test_pdf_text_extraction_keeps_pages_and_boxes():
    doc = fitz.open()
    for t in ("Doanh thu 410 ty dong", "Loi nhuan 28 ty dong"):
        doc.new_page().insert_text((72, 72), t)
    result = await get_ocr_engine().extract(doc.tobytes(), "application/pdf")
    assert result.page_count == 2
    assert [b.page_number for b in result.blocks] == [1, 2]
    assert result.blocks[0].bbox["page_width"] > 0


async def test_pdf_without_text_layer_raises_clear_error():
    doc = fitz.open()
    doc.new_page()
    with pytest.raises(UnsupportedDocumentError):
        await get_ocr_engine().extract(doc.tobytes(), "application/pdf")


async def test_unsupported_mime():
    with pytest.raises(UnsupportedDocumentError):
        await get_ocr_engine().extract(b"x", "application/zip")


# ─────────────────────────────────────────────────────────────── W8: nâng cấp pipeline bóc tách
import math  # noqa: E402
import threading  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from app.infrastructure.document_processing.chunker import _chunk_table, _split_long  # noqa: E402
from app.infrastructure.document_processing.embedder import (  # noqa: E402
    OpenAICompatEmbedder,
    _truncate_and_normalize,
)
from app.infrastructure.document_processing.layout import (  # noqa: E402
    TextLine,
    group_lines_into_paragraphs,
    make_bbox,
    normalize_bbox,
    scale_box,
    unrotate_box,
)
from app.infrastructure.document_processing.ocr import (  # noqa: E402
    OcrCancelledError,
    OcrOptions,
    OcrPage,
    PdfEngine,
    _clean_ocr_text,
    _is_ca_signature_text,
    _is_companion_seal_box,
    _is_narrow_seal_block,
    _is_predominantly_vertical,
    evaluate_page_review,
)
from app.infrastructure.document_processing.table_parser import (  # noqa: E402
    TableCell,
    TableData,
    detect_tables_from_lines,
    extract_pdf_tables,
)


class _FakeOcrModel:
    """Model OCR giả: trả dòng chữ theo tọa độ PIXEL của ảnh render."""

    name = "fake-ocr"

    def __init__(self, lines: list[TextLine]):
        self._lines = lines
        self.calls = 0
        self.last_image = None

    def recognize(self, image):
        self.calls += 1
        self.last_image = image
        return list(self._lines)


# ---- ocr.py: bộ lọc chữ ký số / con dấu / CJK ------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        "Digitally signed by CONG TY ABC",
        "Ký bởi: NGÂN HÀNG TMCP XYZ",
        "Chữ ký số hợp lệ",
        "OID.0.9.2342.19200300.100.1.1=MST:0101234567",
        "/Filter adbe.pkcs7.detached",
    ],
)
def test_ca_signature_text_detected(text):
    assert _is_ca_signature_text(text)


def test_normal_text_is_not_ca_signature():
    assert not _is_ca_signature_text("Điều 1. Ngân hàng cấp hạn mức tín dụng 10 tỷ đồng")


def test_clean_ocr_text_strips_cjk_and_seal_noise():
    assert _clean_ocr_text("Hợp  đồng 中国 tín dụng ★ số 12") == "Hợp đồng tín dụng số 12"
    assert _clean_ocr_text("中国", "en") == "中国"  # chỉ lọc khi ngôn ngữ là tiếng Việt
    assert _clean_ocr_text("") == ""


def test_seal_box_heuristics():
    sig = (300.0, 700.0, 500.0, 760.0)
    assert _is_companion_seal_box((200.0, 705.0, 290.0, 755.0), [sig])  # sát bên trái khung ký số
    assert not _is_companion_seal_box((20.0, 100.0, 120.0, 140.0), [sig])  # ở xa
    assert _is_narrow_seal_block((0.0, 0.0, 80.0, 60.0), "CONG TY\nCO PHAN\nNAM VIET")
    assert not _is_narrow_seal_block((0.0, 0.0, 400.0, 60.0), "Đoạn văn bản dài bình thường của hợp đồng")


def _pdf_bytes(*texts: str) -> bytes:
    doc = fitz.open()
    for t in texts:
        page = doc.new_page()
        if t:
            page.insert_text((72, 72), t)
    return doc.tobytes()


async def test_scanned_page_is_ocred_and_boxes_scaled_to_points():
    # dpi=144 -> ảnh gấp đôi kích thước trang, bbox OCR (pixel) phải chia 2 để về point
    model = _FakeOcrModel(
        [
            TextLine("Điều 1. Phạm vi điều chỉnh 中", (144.0, 144.0, 800.0, 170.0), 0.95),
            TextLine("rác độ tin cậy thấp", (144.0, 400.0, 600.0, 420.0), 0.2),
        ]
    )
    engine = PdfEngine(model=model, opts=OcrOptions(dpi=144, detect_tables=False))
    result = await engine.extract(_pdf_bytes(""), "application/pdf")

    assert model.calls == 1
    assert result.pages[0].extraction == "ocr"
    assert [b.text for b in result.blocks] == ["Điều 1. Phạm vi điều chỉnh"]
    bbox = result.blocks[0].bbox
    assert bbox["x0"] == pytest.approx(72.0, abs=0.5) and bbox["y0"] == pytest.approx(72.0, abs=0.5)
    norm = normalize_bbox(bbox)
    assert norm is not None and all(0.0 <= v <= 1.0 for v in norm)


async def test_page_with_only_ca_signature_falls_back_to_ocr():
    model = _FakeOcrModel([TextLine("Nội dung trang scan hợp đồng tín dụng", (100, 100, 900, 130), 0.9)])
    engine = PdfEngine(model=model, opts=OcrOptions(detect_tables=False))
    result = await engine.extract(_pdf_bytes("Digitally signed by CONG TY ABC"), "application/pdf")
    assert model.calls == 1
    assert result.blocks[0].text == "Nội dung trang scan hợp đồng tín dụng"
    assert all("Digitally" not in b.text for b in result.blocks)


def test_cancel_event_stops_extraction():
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(OcrCancelledError):
        PdfEngine()._extract_sync(_pdf_bytes("Doanh thu 410 ty dong ABC"), cancel)


# ---- layout.py ----------------------------------------------------------------------------
def test_scale_and_normalize_bbox():
    assert scale_box((10, 20, 30, 40), 0.5) == (5, 10, 15, 20)
    bbox = make_bbox((-5, 10, 700, 50), 595, 842)  # bị kẹp vào trong trang
    assert bbox["x0"] == 0 and bbox["x1"] == 595
    assert normalize_bbox(bbox) == [0.0, round(10 / 842, 5), 1.0, round(50 / 842, 5)]
    assert normalize_bbox(None) is None


def test_paragraphs_break_on_vietnamese_legal_headings():
    lines = [
        TextLine("Điều 1. Phạm vi", (0, 0, 300, 10)),
        TextLine("nội dung tiếp theo của điều 1", (0, 12, 300, 22)),
        TextLine("Điều 2. Đối tượng áp dụng", (0, 24, 300, 34)),
        TextLine("a) Ngân hàng thương mại", (0, 36, 300, 46)),
    ]
    paras = group_lines_into_paragraphs(lines)
    assert [p.text.split("\n")[0] for p in paras] == [
        "Điều 1. Phạm vi",
        "Điều 2. Đối tượng áp dụng",
        "a) Ngân hàng thương mại",
    ]
    assert paras[0].text.endswith("nội dung tiếp theo của điều 1")


# ---- table_parser.py ------------------------------------------------------------------------
def test_detect_tables_from_ocr_lines():
    lines = [
        TextLine("Chỉ tiêu", (0, 0, 60, 10)),
        TextLine("2025", (200, 0, 240, 10)),
        TextLine("Doanh thu", (0, 15, 70, 25)),
        TextLine("410", (200, 15, 230, 25)),
        TextLine("Lợi nhuận", (0, 30, 70, 40)),
        TextLine("28", (200, 30, 220, 40)),
        TextLine("Ghi chú: số liệu đã kiểm toán", (0, 100, 300, 110)),
    ]
    tables, rest = detect_tables_from_lines(lines)
    assert len(tables) == 1
    t = tables[0]
    assert (t.n_rows, t.n_cols, t.source) == (3, 2, "ocr")
    assert t.to_markdown().splitlines() == [
        "| Chỉ tiêu | 2025 |",
        "| --- | --- |",
        "| Doanh thu | 410 |",
        "| Lợi nhuận | 28 |",
    ]
    assert [ln.text for ln in rest] == ["Ghi chú: số liệu đã kiểm toán"]


def test_two_fragment_paragraph_is_not_a_table():
    lines = [TextLine("Hợp đồng số", (0, 0, 80, 10)), TextLine("12/2025", (300, 0, 360, 10))]
    tables, rest = detect_tables_from_lines(lines)
    assert tables == [] and len(rest) == 2


# ---- chunker.py ------------------------------------------------------------------------------
def _long_table(n_rows: int) -> TableData:
    cells = [TableCell(0, 0, "Chỉ tiêu"), TableCell(0, 1, "Giá trị")]
    for r in range(1, n_rows):
        cells += [TableCell(r, 0, f"Khoản mục số {r}"), TableCell(r, 1, f"{r * 1000} triệu đồng")]
    return TableData(n_rows=n_rows, n_cols=2, box=(0, 0, 500, 800), cells=cells)


def test_long_table_chunks_repeat_header():
    table = _long_table(40)
    block = OcrBlock(page_number=1, paragraph_index=0, text=table.to_markdown(), block_type="table", table=table)
    chunks = _chunk_table(block, max_chars=300, overlap_chars=50)
    assert len(chunks) > 1
    for c in chunks:
        lines = c.text.splitlines()
        assert lines[:2] == ["| Chỉ tiêu | Giá trị |", "| --- | --- |"]
        assert c.block_type == "table" and len(c.text) <= 300
    body = [ln for c in chunks for ln in c.text.splitlines()[2:]]
    assert len(body) == 39 and len(set(body)) == 39  # mỗi hàng xuất hiện đúng 1 lần


def test_table_block_is_always_its_own_chunk():
    table = _long_table(3)
    blocks = [
        _block(1, 0, "Đoạn mở đầu"),
        OcrBlock(page_number=1, paragraph_index=1, text=table.to_markdown(), block_type="table", table=table),
        _block(1, 2, "Đoạn kết"),
    ]
    chunks = chunk_blocks(blocks, max_chars=1200, overlap_chars=150)
    assert [c.block_type for c in chunks] == ["text", "table", "text"]


def test_split_long_cuts_on_whitespace_only():
    words = ["ngân", "hàng", "thẩm", "định", "tín", "dụng", "doanh", "nghiệp"]
    text = " ".join(words[i % len(words)] for i in range(400))
    parts = _split_long(text, max_chars=120, overlap=30)
    assert len(parts) > 1
    for p in parts:
        assert len(p) <= 120
        assert all(w in words for w in p.split())  # không có âm tiết bị cắt đôi


# ---- embedder.py -----------------------------------------------------------------------------
def test_truncate_and_normalize():
    out = _truncate_and_normalize([3.0, 4.0, 12.0], 2)
    assert out == pytest.approx([0.6, 0.8])
    assert _truncate_and_normalize([0.0, 0.0, 1.0], 2) == [0.0, 0.0]


def _fake_embedder(dim_returned: int, dim: int = 4) -> OpenAICompatEmbedder:
    emb = object.__new__(OpenAICompatEmbedder)

    async def create(*, model, input, dimensions):  # noqa: A002 - giữ đúng chữ ký OpenAI SDK
        data = [SimpleNamespace(index=i, embedding=[1.0] * dim_returned) for i in range(len(input))]
        return SimpleNamespace(data=list(reversed(data)))

    emb._client = SimpleNamespace(embeddings=SimpleNamespace(create=create))
    emb.model_name, emb.dim, emb._batch = "fake", dim, 2
    return emb


async def test_embedder_truncates_larger_vectors_in_batches():
    vecs = await _fake_embedder(dim_returned=8).embed(["a", "b", "c"])
    assert len(vecs) == 3
    for v in vecs:
        assert len(v) == 4 and math.isclose(math.sqrt(sum(x * x for x in v)), 1.0)


async def test_embedder_rejects_smaller_vectors():
    with pytest.raises(ValueError):
        await _fake_embedder(dim_returned=2).embed(["a"])


# ---- W9: các kịch bản đặc tả kiểm thử tự động bổ sung (mục 3.1) -----------------------------
def test_ca_signature_and_seal_filtering():
    """Kiểm chứng bộ lọc chữ ký số CA, khung con dấu đi kèm và làm sạch rác CJK."""
    assert _is_ca_signature_text("Digitally signed by CONG TY CO PHAN THEP HOA BINH")
    assert _is_ca_signature_text("Ký bởi: CÔNG TY TNHH MTV ABC")
    assert _is_ca_signature_text("OID.0.9.2342.19200300.100.1.1=MST:0101234567")
    assert not _is_ca_signature_text("Doanh thu thuần về bán hàng và cung cấp dịch vụ: 410.000.000.000 đồng")

    sig_box = (320.0, 680.0, 520.0, 740.0)
    assert _is_companion_seal_box((210.0, 685.0, 305.0, 735.0), [sig_box])
    assert _is_narrow_seal_block((10.0, 10.0, 85.0, 70.0), "CONG TY\nCO PHAN\nHOA BINH")
    assert _clean_ocr_text("Lợi nhuận sau thuế 利润 28.500 triệu ★ đồng") == "Lợi nhuận sau thuế 28.500 triệu đồng"


def test_cooperative_cancellation_stops_extraction():
    cancel_event = threading.Event()
    cancel_event.set()
    with pytest.raises(OcrCancelledError):
        PdfEngine()._extract_sync(_pdf_bytes("Bảng cân đối kế toán năm 2025"), cancel_event)


def test_scale_box_and_bbox_norm():
    scaled = scale_box((144.0, 288.0, 432.0, 576.0), 72.0 / 144.0)
    assert scaled == (72.0, 144.0, 216.0, 288.0)
    bbox = make_bbox(scaled, 595.0, 842.0)
    norm = normalize_bbox(bbox)
    assert norm is not None and len(norm) == 4
    assert all(0.0 <= coord <= 1.0 for coord in norm)


def test_group_lines_splits_on_vietnamese_legal_headings():
    lines = [
        TextLine("Chương II. QUY ĐỊNH CẤP TÍN DỤNG", (0, 0, 400, 12)),
        TextLine("Mục I. Nguyên tắc chung", (0, 16, 400, 28)),
        TextLine("Điều 1. Phạm vi áp dụng", (0, 32, 400, 44)),
        TextLine("Áp dụng cho khách hàng doanh nghiệp.", (0, 46, 400, 58)),
        TextLine("Khoản 2. Điều kiện vay vốn", (0, 62, 400, 74)),
        TextLine("a) Có năng lực pháp luật dân sự", (0, 78, 400, 90)),
    ]
    paras = group_lines_into_paragraphs(lines)
    headings = [p.text.splitlines()[0] for p in paras]
    assert headings == [
        "Chương II. QUY ĐỊNH CẤP TÍN DỤNG",
        "Mục I. Nguyên tắc chung",
        "Điều 1. Phạm vi áp dụng",
        "Khoản 2. Điều kiện vay vốn",
        "a) Có năng lực pháp luật dân sự",
    ]


def test_detect_tables_from_lines_and_to_markdown():
    lines = [
        TextLine("Chỉ tiêu", (10, 0, 80, 10)),
        TextLine("Năm 2024", (180, 0, 240, 10)),
        TextLine("Năm 2025", (320, 0, 380, 10)),
        TextLine("Doanh thu thuần", (10, 16, 110, 26)),
        TextLine("350.000", (180, 16, 235, 26)),
        TextLine("410.000", (320, 16, 375, 26)),
        TextLine("Lợi nhuận sau thuế", (10, 32, 120, 42)),
        TextLine("22.000", (180, 32, 230, 42)),
        TextLine("28.500", (320, 32, 370, 42)),
    ]
    tables, rest = detect_tables_from_lines(lines)
    assert len(tables) == 1 and not rest
    md = tables[0].to_markdown()
    assert "| Chỉ tiêu | Năm 2024 | Năm 2025 |" in md
    assert "| --- | --- | --- |" in md
    assert "| Doanh thu thuần | 350.000 | 410.000 |" in md


def test_extract_pdf_tables_removes_empty_phantom_columns():
    """Bảng PyMuPDF có cột rỗng ảo (do nét kẻ đôi hoặc merged cell) phải được lọc bỏ."""
    fake_tab = SimpleNamespace(
        bbox=(50.0, 100.0, 500.0, 220.0),
        rows=[
            SimpleNamespace(
                cells=[
                    (50.0, 100.0, 200.0, 130.0),
                    (200.0, 100.0, 202.0, 130.0),  # cột rỗng ảo rộng 2pt
                    (202.0, 100.0, 350.0, 130.0),
                ]
            ),
            SimpleNamespace(
                cells=[
                    (50.0, 130.0, 200.0, 160.0),
                    (200.0, 130.0, 202.0, 160.0),
                    (202.0, 130.0, 350.0, 160.0),
                ]
            ),
        ],
        extract=lambda: [
            ["Chỉ tiêu", "", "Số cuối năm"],
            ["Tổng tài sản", None, "850.000"],
        ],
    )
    fake_page = SimpleNamespace(
        find_tables=lambda: SimpleNamespace(tables=[fake_tab]),
    )
    tables = extract_pdf_tables(fake_page)
    assert len(tables) == 1
    t = tables[0]
    assert t.n_rows == 2 and t.n_cols == 2  # cột rỗng giữa đã bị loại bỏ
    assert t.to_grid() == [
        ["Chỉ tiêu", "Số cuối năm"],
        ["Tổng tài sản", "850.000"],
    ]


def test_chunk_table_repeats_header_when_split():
    table = _long_table(50)
    block = OcrBlock(
        page_number=1,
        paragraph_index=0,
        text=table.to_markdown(),
        block_type="table",
        table=table,
    )
    chunks = chunk_blocks([block], max_chars=1200, overlap_chars=150)
    assert len(chunks) >= 2
    for c in chunks:
        lines = c.text.splitlines()
        assert lines[0] == "| Chỉ tiêu | Giá trị |"
        assert lines[1] == "| --- | --- |"


def test_chunker_never_splits_mid_vietnamese_word():
    sentence = "Công ty Cổ phần Thép Hòa Bình đề nghị cấp hạn mức tín dụng ngắn hạn phục vụ sản xuất kinh doanh"
    long_text = " ".join([sentence] * 30)
    chunks = chunk_blocks([_block(1, 0, long_text)], max_chars=250, overlap_chars=40)
    valid_tokens = set(sentence.split())
    assert len(chunks) > 5
    for c in chunks:
        for tok in c.text.split():
            assert tok in valid_tokens


def test_truncate_and_normalize_vector_to_1024_dim():
    raw_vec = [float((i % 7) + 1) for i in range(1536)]
    out = _truncate_and_normalize(raw_vec, 1024)
    assert len(out) == 1024
    l2_norm = math.sqrt(sum(v * v for v in out))
    assert l2_norm == pytest.approx(1.0, rel=1e-6)


def test_unrotate_box_all_angles():
    w, h = 600.0, 800.0
    box = (100.0, 50.0, 300.0, 120.0)
    assert unrotate_box(box, 0, w, h) == box
    # 90° CW: (x, y) = (y', H - x') -> x in [50, 120], y in [800-300, 800-100] = [500, 700]
    assert unrotate_box(box, 90, w, h) == (50.0, 500.0, 120.0, 700.0)
    # 270° CW (90° CCW): (x, y) = (W - y', x') -> x in [600-120, 600-50] = [480, 550], y in [100, 300]
    assert unrotate_box(box, 270, w, h) == (480.0, 100.0, 550.0, 300.0)
    # 180°: (x, y) = (W - x', H - y')
    assert unrotate_box(box, 180, w, h) == (300.0, 680.0, 500.0, 750.0)


def test_is_predominantly_vertical_detection():
    horiz_boxes = [(10.0, 20.0 * i, 250.0, 20.0 * i + 14.0) for i in range(10)]
    vert_boxes = [(20.0 * i, 10.0, 20.0 * i + 14.0, 250.0) for i in range(10)]
    assert _is_predominantly_vertical(horiz_boxes) is False
    assert _is_predominantly_vertical(vert_boxes) is True
    # Trang ngang có 2 khung dọc nhỏ vẫn giữ nguyên hướng ngang
    assert _is_predominantly_vertical(horiz_boxes + vert_boxes[:2]) is False


async def test_ocr_blocks_rotated_page_extracts_content_and_unrotates_bbox():
    class _FakeRotatedModel:
        name = "fake-rotated"

        def recognize(self, image):
            lines, _ = self.recognize_with_orientation(image)
            return lines

        def recognize_with_orientation(self, image):
            # Trang gốc dọc (W < H) sau khi xoay 90° CW có kích thước pixel (rot_w=image.height, rot_h=image.width)
            return (
                [
                    TextLine("THUYET MINH BAO CAO TAI CHINH", (100.0, 50.0, 600.0, 80.0), 0.96),
                    TextLine("Chi tieu", (100.0, 150.0, 250.0, 180.0), 0.95),
                    TextLine("So cuoi nam", (400.0, 150.0, 600.0, 180.0), 0.95),
                    TextLine("Tai san co dinh", (100.0, 200.0, 280.0, 230.0), 0.94),
                    TextLine("1.250.000", (400.0, 200.0, 580.0, 230.0), 0.97),
                    TextLine("Khau hao luy ke", (100.0, 250.0, 280.0, 280.0), 0.93),
                    TextLine("(350.000)", (400.0, 250.0, 580.0, 280.0), 0.96),
                ],
                90,
            )

    doc = fitz.open()
    doc.new_page(width=595, height=842)  # trang dọc không có text layer
    engine = PdfEngine(model=_FakeRotatedModel(), opts=OcrOptions(dpi=72))
    res = await engine.extract(doc.tobytes(), "application/pdf")

    assert res.page_count == 1
    assert len(res.blocks) == 2
    assert res.blocks[0].block_type == "text"
    assert "THUYET MINH" in res.blocks[0].text
    assert res.blocks[1].block_type == "table"
    assert "| Chi tieu | So cuoi nam |" in res.blocks[1].text
    assert "| Tai san co dinh | 1.250.000 |" in res.blocks[1].text

    # Bbox phải được ánh xạ ngược về trang dọc gốc (width=595, height=842)
    for b in res.blocks:
        assert b.bbox is not None
        assert 0.0 <= b.bbox["x0"] < b.bbox["x1"] <= 595.0
        assert 0.0 <= b.bbox["y0"] < b.bbox["y1"] <= 842.0
    # Khối tiêu đề ở y'=[50..80], x'=[100..600] sau unrotate 90° CW -> x=[50..80], y=[242..742]
    assert res.blocks[0].bbox["x0"] == pytest.approx(50.0, abs=1.0)
    assert res.blocks[0].bbox["x1"] == pytest.approx(80.0, abs=1.0)
    assert res.blocks[0].bbox["y0"] == pytest.approx(242.0, abs=1.0)
    assert res.blocks[0].bbox["y1"] == pytest.approx(742.0, abs=1.0)


# ---- OCR Hub phase 1: số liệu theo trang và nhãn "Cần kiểm tra" ------------------------------
class _FakeOrientedModel(_FakeOcrModel):
    """Model giả báo sẵn góc đã xoay."""

    def __init__(self, lines: list[TextLine], angle: int):
        super().__init__(lines)
        self._angle = angle

    def recognize_with_orientation(self, image):
        return self.recognize(image), self._angle


async def _ocr_scan(model, **opts):
    engine = PdfEngine(model=model, opts=OcrOptions(dpi=72, detect_tables=False, **opts))
    return await engine.extract(_pdf_bytes(""), "application/pdf")


@pytest.mark.parametrize("angle", [0, 90, 270])
async def test_page_records_applied_rotation(angle):
    model = _FakeOrientedModel([TextLine("Bảng cân đối kế toán", (100, 100, 400, 120), 0.95)], angle)
    result = await _ocr_scan(model)
    raw = result.to_raw_document()
    assert raw["schema_version"] == "1.1"
    assert raw["pages"][0]["rotation_applied"] == angle
    assert raw["stats"]["rotated_pages"] == ([1] if angle else [])


async def test_page_counts_dropped_lines_and_weights_confidence():
    long_text, short_text = "a" * 90, "b" * 10
    model = _FakeOcrModel(
        [
            TextLine(long_text, (50, 50, 500, 62), 0.9),
            TextLine(short_text, (50, 400, 200, 412), 0.6),  # đủ xa để thành khối riêng
            TextLine("dòng quá mờ", (50, 600, 200, 612), 0.2),
            TextLine("中国", (50, 700, 200, 712), 0.1),  # rỗng sau khi làm sạch: không tính
        ]
    )
    result = await _ocr_scan(model)
    page = result.pages[0]
    assert len(result.blocks) == 2
    assert (page.kept_lines, page.dropped_lines) == (2, 1)
    assert page.confidence == pytest.approx(0.87)
    assert page.review_reasons == ["MANY_DROPPED_LINES"] and page.needs_review
    stats = result.to_raw_document()["stats"]
    assert stats["confidence"] == pytest.approx(0.87)
    assert stats["review_pages"] == [1]


async def test_text_layer_page_has_no_ocr_metrics_even_when_ocr_ran_and_lost():
    # Text layer ngắn hơn ngưỡng nên có chạy OCR, nhưng OCR ra ít chữ hơn -> giữ text layer
    model = _FakeOrientedModel([TextLine("ab", (100, 100, 120, 112), 0.55)], 90)
    engine = PdfEngine(model=model, opts=OcrOptions(min_text_chars_per_page=50, detect_tables=False))
    result = await engine.extract(_pdf_bytes("Doanh thu 410 ty dong"), "application/pdf")
    page = result.pages[0]
    assert model.calls == 1 and page.extraction == "text_layer"
    assert (page.confidence, page.kept_lines, page.dropped_lines, page.rotation_applied) == (None, None, None, 0)
    assert not page.needs_review
    assert result.to_raw_document()["stats"]["confidence"] is None


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (OcrPage(1, extraction="ocr", confidence=0.79), ["LOW_CONFIDENCE"]),
        (OcrPage(1, extraction="ocr", confidence=0.80), []),  # đúng bằng ngưỡng
        (OcrPage(1, extraction="ocr", kept_lines=8, dropped_lines=2), ["MANY_DROPPED_LINES"]),
        (OcrPage(1, extraction="ocr", kept_lines=9, dropped_lines=1), []),  # đúng bằng ngưỡng
        (OcrPage(1, extraction="skipped"), ["PAGE_SKIPPED"]),
        (OcrPage(1, warnings=["Vượt giới hạn trang OCR"]), ["OCR_WARNING"]),
        (OcrPage(1), []),
    ],
)
def test_evaluate_page_review(page, expected):
    assert evaluate_page_review(page, conf_threshold=0.80, dropped_ratio=0.10) == expected
