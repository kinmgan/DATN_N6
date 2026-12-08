"""Ingest các content PENDING của workspace DHC bằng PaddleOCR cấu hình nhẹ (G1.1, evaluation v2).

Vì sao cần: worker mặc định (PP-OCRv5 server det + latin_PP-OCRv5_mobile_rec + textline orientation) trên máy
dev Windows/CPU này cực chậm (~100-130 s/trang, do model rec v5 chạy chậm trên Paddle 3.3.1 CPU) và crash native
(access violation). Script này dùng ĐÚNG pipeline `IngestionService` (render, OCR, nhận dạng bảng, chunk, embed),
chỉ tiêm model OCR khác qua `get_ocr_engine(model=...)`: PP-OCRv3 (mobile det + latin_PP-OCRv3_mobile_rec),
tắt textline orientation. Không sửa backend/app/**.
Lưu ý: rec v3 trả chữ KHÔNG dấu (ASCII); chữ số/ký hiệu nguyên vẹn. Ghi rõ trong report.

Chạy mỗi tài liệu trong 1 tiến trình (chịu crash):
    cd backend && .venv/Scripts/python.exe ../evals/tools/ocr_ingest_pending.py <content_id> [<content_id> ...]
"""

from __future__ import annotations

import asyncio
import sys
import time
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.infrastructure.document_processing.ocr import PaddleOcrModel, get_ocr_engine  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.knowledge.services.ingestion_service import IngestionService  # noqa: E402


class LightPaddleOcrModel(PaddleOcrModel):
    def _build_kwargs(self):
        kw = super()._build_kwargs()
        kw["use_textline_orientation"] = False
        return kw


async def main(cids: list[str]) -> None:
    model = LightPaddleOcrModel(lang="vi", device="cpu", enable_mkldnn=False, ocr_version="PP-OCRv3")
    engine = get_ocr_engine(model=model)
    try:
        for c in cids:
            t = time.time()
            async with session_scope() as session:
                n = await IngestionService(session, ocr=engine).ingest(uuid.UUID(c))
            print(f"[INGESTED] {c} chunks={n} secs={round(time.time() - t)}", flush=True)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
