"""Ingest một tài liệu từ bản phiên âm LLM-vision (JSON) qua pipeline chunk/embed có sẵn (G1.1, evaluation v2).

JSON: {"content_id", "engine", "pages": [{"page": <trang PDF vật lý>, "blocks": ["text hoặc bảng markdown", ...]}]}
Dùng `IngestionService` với một OcrEngine giả trả sẵn `OcrResult` (không bbox => CHK-02 n/a). Không sửa backend/app/**.

    cd backend && .venv/Scripts/python.exe ../evals/tools/ingest_vision_transcript.py ../DATA/vision_ocr/DHCD2026.json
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

from vision_blocks import transcript_to_blocks  # noqa: E402

from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.infrastructure.document_processing.ocr import OcrPage, OcrResult  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.knowledge.services.ingestion_service import IngestionService  # noqa: E402


class TranscriptEngine:
    def __init__(self, data: dict) -> None:
        self.data = data

    async def extract(self, _data: bytes, _mime: str, **_kw) -> OcrResult:
        blocks, page_numbers = transcript_to_blocks(self.data["pages"])
        pages = [OcrPage(page_number=n, extraction="ocr") for n in page_numbers]
        return OcrResult(page_count=len(pages), blocks=blocks, pages=pages, engine=self.data.get("engine", "vision"))


async def main(path: str) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        async with session_scope() as session:
            n = await IngestionService(session, ocr=TranscriptEngine(data)).ingest(uuid.UUID(data["content_id"]))
        print(f"[INGESTED] {data['content_id']} chunks={n} engine={data['engine']}")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
