"""Thay chunk của MỘT SỐ TRANG của tài liệu đã INDEXED bằng bản phiên âm LLM-vision (G1.1, evaluation v2).

Dùng cho trang bảng xoay ngang mà PaddleOCR đọc ra rác. Giữ nguyên content_id/trạng thái; chỉ xoá chunk của các trang
trong JSON rồi chunk + embed lại bằng đúng chunker/embedder của backend. Không sửa backend/app/**.

    cd backend && .venv/Scripts/python.exe ../evals/tools/patch_pages_from_transcript.py ../DATA/vision_ocr/BCTC6T_rotated_pages.json
"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import delete  # noqa: E402
from vision_blocks import transcript_to_blocks  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.infrastructure.document_processing import chunk_blocks, get_embedder  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.knowledge.models import DocumentChunk  # noqa: E402


async def main(path: str) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cid = uuid.UUID(data["content_id"])
    pages = [int(p["page"]) for p in data["pages"]]
    s = get_settings()
    embedder = get_embedder()
    blocks, _ = transcript_to_blocks(data["pages"])
    pieces = chunk_blocks(blocks, max_chars=s.chunk_max_chars, overlap_chars=s.chunk_overlap_chars)
    vectors = await embedder.embed([p.text for p in pieces])
    try:
        async with session_scope() as session:
            res = await session.execute(
                delete(DocumentChunk).where(DocumentChunk.content_id == cid, DocumentChunk.page_number.in_(pages))
            )
            for p, v in zip(pieces, vectors, strict=True):
                session.add(
                    DocumentChunk(
                        content_id=cid,
                        chunk_text=p.text,
                        page_number=p.page_number,
                        paragraph_index=p.paragraph_index,
                        bounding_boxes=p.bounding_boxes,
                        embedding=v,
                        embedding_model=embedder.model_name,
                        embedding_dim=len(v),
                    )
                )
        print(f"[PATCHED] {cid} pages={pages} deleted={res.rowcount} inserted={len(pieces)}")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
