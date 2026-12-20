"""Bảng BCTC dạng chữ (OCR) được nhận là bảng; đoạn kéo thêm không đẩy kết quả khác ra; calculate bắt biến không dùng."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.modules.investigation.tools import hybrid_search as hs
from app.modules.investigation.tools.calculate import CalculateTool, find_unused_variables

# Đuôi bảng KQKD trang 76 BCTN 2025 (OCR thành dòng chữ, không có ký tự `|`)
KQKD_TAIL = (
    "457.330.182.589 279.222.800.993\n"
    "51 16. Chi phí thuế TNDN hiện hành 30.1 (64.313.115.425) (37.951.251.211)\n"
    "52 17. Thu nhập thuế TNDN hoãn lại 30.3 71.268.403 925.102.430\n"
    "60 18. Lợi nhuận thuần sau thuế TNDN 393.088.335.567 242.196.652.212\n"
    "70 21. Lãi cơ bản trên cổ phiếu 23.4 3.988 2.460"
)
NARRATIVE = (
    "Hệ số vòng quay hàng tồn kho năm 2025 đạt 5,99 lần.\n"
    "Doanh thu năm 2025 đạt 3.631.039.418.696 đồng, tăng 0,96% so với năm trước.\n"
    "Lợi nhuận sau thuế đạt 393.088.335.567 đồng."
)


def test_ocr_financial_table_is_detected_as_table() -> None:
    assert hs._has_numeric_table_signal(KQKD_TAIL)
    assert hs._has_numeric_table_signal("| Chỉ tiêu | 2025 |\n| --- | --- |\n| Doanh thu | 3.631.039 |")
    assert not hs._has_numeric_table_signal(NARRATIVE)
    assert not hs._has_numeric_table_signal("")


def _hit(page: int, text: str) -> hs.ChunkHit:
    chunk = SimpleNamespace(
        chunk_id=uuid.uuid4(), content_id=uuid.uuid4(), page_number=page, paragraph_index=1, chunk_text=text
    )
    return hs.ChunkHit(chunk=chunk, distance=0.3)


class _Scalars:
    def __init__(self, rows: list) -> None:
        self._rows = rows

    def all(self) -> list:
        return self._rows


class _NeighborSession:
    """Mọi truy vấn hàng xóm đều trả về đúng một chunk bảng mới."""

    async def scalars(self, _stmt):
        nxt = SimpleNamespace(
            chunk_id=uuid.uuid4(), content_id=uuid.uuid4(), page_number=1, paragraph_index=2, chunk_text=KQKD_TAIL
        )
        return _Scalars([nxt])


@pytest.mark.asyncio
async def test_neighbor_chunks_are_added_not_displacing(monkeypatch) -> None:
    monkeypatch.setattr(hs.DocumentChunk, "is_current", classmethod(lambda cls: True), raising=False)
    hits = [_hit(i, KQKD_TAIL if i < 2 else NARRATIVE) for i in range(8)]

    out = await hs.expand_neighbor_chunks(_NeighborSession(), hits=hits, top_k=8, expand_legal_articles=False)

    original_ids = [h.chunk.chunk_id for h in hits]
    assert [h.chunk.chunk_id for h in out if h.chunk.chunk_id in original_ids] == original_ids
    assert len(out) == 10  # 8 kết quả gốc + 2 đoạn kéo thêm


def test_find_unused_variables() -> None:
    assert find_unused_variables("(dt - gv) / dt * 100", {"dt": 1571.38, "gv": 1351.4}) == []
    assert find_unused_variables("(1571.38 - 1351.4) / 1571.38 * 100", {"dt": 1571.38, "gv": 1351.4}) == []
    assert find_unused_variables("(1833.78 - 1388.56) / 1833.78 * 100", {"dt": 1571.38, "gv": 1351.4}) == ["dt", "gv"]
    assert find_unused_variables("1 + 1", {}) == []
    assert find_unused_variables("1 +", {"a": 1.0}) == []  # lỗi cú pháp để evaluator báo


@pytest.mark.asyncio
async def test_calculate_rejects_copied_numbers_of_another_period() -> None:
    res = await CalculateTool().run(
        formula_name="Biên gộp 6T/2025",
        expression="(1833.78 - 1388.56) / 1833.78 * 100",
        variables={"gia_von_6t_2025": 1351.4, "doanh_thu_6t_2025": 1571.38},
    )
    assert res.is_error
    assert "gia_von_6t_2025" in res.content["error"]
